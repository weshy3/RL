# Copyright (c) 2021-2024, The RSL-RL Project Developers.
# All rights reserved.
# Original code is licensed under the BSD-3-Clause license.
#
# Copyright (c) 2022-2025, The Isaac Lab Project Developers.
# All rights reserved.
#
# Copyright (c) 2025-2026, The Legged Lab Project Developers.
# All rights reserved.
#
# This file contains code derived from the RSL-RL, Isaac Lab, and Legged Lab Projects,
# and is distributed under the BSD-3-Clause license.

from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import numpy as np
import torch


class AMPLoader:
    """Loader for configurable multi-frame AMP expert observations."""

    ROOT_LIN_VEL_SIZE = 3
    ROOT_ANG_VEL_SIZE = 3
    PROJECTED_GRAVITY_SIZE = 3
    JOINT_POSE_SIZE = 21
    JOINT_VEL_SIZE = 21

    JOINT_POSE_START_IDX = ROOT_LIN_VEL_SIZE + ROOT_ANG_VEL_SIZE + PROJECTED_GRAVITY_SIZE
    JOINT_POSE_END_IDX = JOINT_POSE_START_IDX + JOINT_POSE_SIZE

    JOINT_VEL_START_IDX = JOINT_POSE_END_IDX
    JOINT_VEL_END_IDX = JOINT_VEL_START_IDX + JOINT_VEL_SIZE

    EXPECTED_SINGLE_FRAME_DIM = (
        ROOT_LIN_VEL_SIZE + ROOT_ANG_VEL_SIZE + PROJECTED_GRAVITY_SIZE + JOINT_POSE_SIZE + JOINT_VEL_SIZE
    )

    def __init__(
        self,
        device,
        time_between_frames,
        amp_obs_frames=1,
        data_dir="",
        preload_transitions=False,
        num_preload_transitions=1000000,
        motion_files=None,
    ):
        del data_dir

        if motion_files is None:
            motion_files = glob.glob("datasets/motion_amp_expert/*")

        if amp_obs_frames < 1:
            raise ValueError(f"amp_obs_frames must be >= 1, got {amp_obs_frames}")

        self.device = torch.device(device)
        self.time_between_frames = float(time_between_frames)
        self.amp_obs_frames = int(amp_obs_frames)

        self.single_frame_dim = None
        self._observation_dim = None

        self.trajectories = []
        self.trajectories_full = []
        self.trajectory_names = []
        self.trajectory_idxs = []
        self.trajectory_lens = []
        self.trajectory_weights = []
        self.trajectory_frame_durations = []
        self.trajectory_num_frames = []

        motion_files = self._expand_motion_files(motion_files)
        if len(motion_files) == 0:
            raise FileNotFoundError("No AMP motion files found. Please check `amp_motion_files` paths.")

        for trajectory_idx, motion_file in enumerate(motion_files):
            self._load_motion_file(trajectory_idx, motion_file)

        self.trajectory_weights = np.asarray(self.trajectory_weights, dtype=np.float64)
        weight_sum = np.sum(self.trajectory_weights)
        if weight_sum <= 0.0:
            raise ValueError("The sum of AMP trajectory weights must be positive.")
        self.trajectory_weights /= weight_sum

        self.trajectory_frame_durations = np.asarray(self.trajectory_frame_durations, dtype=np.float32)
        self.trajectory_lens = np.asarray(self.trajectory_lens, dtype=np.float32)
        self.trajectory_num_frames = np.asarray(self.trajectory_num_frames, dtype=np.int64)
        self._observation_dim = self.amp_obs_frames * self.single_frame_dim

        self.preload_transitions = bool(preload_transitions)
        if self.preload_transitions:
            print(
                f"Preloading {num_preload_transitions} AMP transitions with {self.amp_obs_frames} consecutive frames."
            )
            traj_idxs = self.weighted_traj_idx_sample_batch(num_preload_transitions)
            start_indices = self.sample_start_indices(traj_idxs)
            self.preloaded_s, self.preloaded_s_next = self.get_transition_batch_by_index(traj_idxs, start_indices)
            print(
                "Finished preloading AMP transitions: "
                f"state_dim={self.observation_dim}, "
                f"single_frame_dim={self.single_frame_dim}, "
                f"obs_frames={self.amp_obs_frames}"
            )

        self.all_trajectories_full = torch.vstack(self.trajectories_full)

    def _load_motion_file(self, trajectory_idx, motion_file):
        motion_path = Path(motion_file)
        suffix = motion_path.suffix.lower()

        if suffix == ".json":
            with motion_path.open("r", encoding="utf-8") as file:
                motion_json = json.load(file)
            if "Frames" not in motion_json:
                raise KeyError(f"Motion file {motion_file} does not contain `Frames`.")
            motion_data = np.asarray(motion_json["Frames"], dtype=np.float32)
            motion_weight = float(motion_json.get("MotionWeight", 1.0))
            frame_duration = float(motion_json.get("FrameDuration", self.time_between_frames))
        elif suffix == ".txt":
            motion_data = np.loadtxt(motion_path, dtype=np.float32)
            motion_weight = 1.0
            frame_duration = self.time_between_frames
        else:
            raise ValueError(f"Unsupported AMP motion file format: {motion_file}")

        if motion_data.ndim == 1:
            motion_data = motion_data.reshape(1, -1)
        if motion_data.ndim != 2:
            raise ValueError(f"Motion file {motion_file} has invalid frame shape: {motion_data.shape}")

        if self.single_frame_dim is None:
            self.single_frame_dim = int(motion_data.shape[1])
            if self.single_frame_dim != self.EXPECTED_SINGLE_FRAME_DIM:
                raise ValueError(
                    "The first AMP motion file has an invalid single-frame dimension: "
                    f"got {self.single_frame_dim}, but the configured field layout requires "
                    f"{self.EXPECTED_SINGLE_FRAME_DIM}."
                )
        elif motion_data.shape[1] != self.single_frame_dim:
            raise ValueError(
                "AMP motion files must share the same single-frame dimension. "
                f"Got {motion_data.shape[1]} in {motion_file}, expected {self.single_frame_dim}."
            )

        minimum_num_frames = self.amp_obs_frames + 1
        if motion_data.shape[0] < minimum_num_frames:
            raise ValueError(
                f"Motion file {motion_file} contains only {motion_data.shape[0]} frames, but at least "
                f"{minimum_num_frames} frames are required for state/next-state sampling with "
                f"amp_obs_frames={self.amp_obs_frames}."
            )
        if frame_duration <= 0.0:
            raise ValueError(f"FrameDuration must be positive in {motion_file}, got {frame_duration}")

        trajectory = torch.as_tensor(motion_data, dtype=torch.float32, device=self.device)
        self.trajectory_names.append(str(motion_path))
        self.trajectories.append(trajectory)
        self.trajectories_full.append(trajectory)
        self.trajectory_idxs.append(trajectory_idx)
        self.trajectory_weights.append(motion_weight)
        self.trajectory_frame_durations.append(frame_duration)

        num_frames = int(motion_data.shape[0])
        trajectory_length = (num_frames - 1) * frame_duration
        self.trajectory_lens.append(trajectory_length)
        self.trajectory_num_frames.append(num_frames)

        print(
            f"Loaded {num_frames} frames, duration={trajectory_length:.4f}s, "
            f"single_frame_dim={self.single_frame_dim}, file={motion_file}"
        )

    def weighted_traj_idx_sample(self):
        return np.random.choice(self.trajectory_idxs, p=self.trajectory_weights)

    def weighted_traj_idx_sample_batch(self, size):
        return np.random.choice(self.trajectory_idxs, size=size, p=self.trajectory_weights, replace=True)

    def sample_start_indices(self, traj_idxs):
        traj_idxs = np.asarray(traj_idxs, dtype=np.int64)
        max_start_indices = self.trajectory_num_frames[traj_idxs] - self.amp_obs_frames - 1
        if np.any(max_start_indices < 0):
            raise RuntimeError("At least one trajectory is too short for AMP sampling.")
        random_values = np.random.random(size=len(traj_idxs))
        return np.floor(random_values * (max_start_indices + 1)).astype(np.int64)

    def traj_time_sample(self, traj_idx):
        max_start_idx = self.trajectory_num_frames[traj_idx] - self.amp_obs_frames - 1
        if max_start_idx < 0:
            raise RuntimeError(f"Trajectory {traj_idx} is too short for AMP sampling.")
        start_idx = np.random.randint(0, max_start_idx + 1)
        return start_idx * self.trajectory_frame_durations[traj_idx]

    def traj_time_sample_batch(self, traj_idxs):
        traj_idxs = np.asarray(traj_idxs, dtype=np.int64)
        start_indices = self.sample_start_indices(traj_idxs)
        return (start_indices * self.trajectory_frame_durations[traj_idxs]).astype(np.float32)

    def get_trajectory(self, traj_idx):
        return self.trajectories_full[traj_idx]

    def _time_to_start_index(self, traj_idx, time):
        frame_duration = self.trajectory_frame_durations[traj_idx]
        num_frames = self.trajectory_num_frames[traj_idx]
        max_start_idx = num_frames - self.amp_obs_frames - 1
        start_idx = int(np.floor(float(time) / frame_duration))
        return int(np.clip(start_idx, 0, max_start_idx))

    def _build_window(self, traj_idx, start_idx):
        trajectory = self.trajectories[traj_idx]
        frame_end_idx = start_idx + self.amp_obs_frames
        frames = trajectory[start_idx:frame_end_idx]
        if frames.shape[0] != self.amp_obs_frames:
            raise RuntimeError(
                f"Invalid AMP state window length: got {frames.shape[0]}, expected {self.amp_obs_frames}"
            )
        return frames.reshape(-1)

    def _build_transition(self, traj_idx, start_idx):
        state = self._build_window(traj_idx, start_idx)
        next_state = self._build_window(traj_idx, start_idx + 1)
        return state, next_state

    def get_frame_at_time(self, traj_idx, time):
        trajectory = self.trajectories[traj_idx]
        frame_duration = self.trajectory_frame_durations[traj_idx]
        frame_idx = int(np.rint(float(time) / frame_duration))
        frame_idx = int(np.clip(frame_idx, 0, trajectory.shape[0] - 1))
        return trajectory[frame_idx]

    def get_frame_at_time_batch(self, traj_idxs, times):
        traj_idxs = np.asarray(traj_idxs, dtype=np.int64)
        times = np.asarray(times, dtype=np.float32)
        frames = [self.get_frame_at_time(traj_idx, time) for traj_idx, time in zip(traj_idxs, times)]
        return torch.stack(frames, dim=0)

    def get_full_frame_at_time(self, traj_idx, time):
        start_idx = self._time_to_start_index(traj_idx, time)
        return self._build_window(traj_idx, start_idx)

    def get_full_frame_at_time_batch(self, traj_idxs, times):
        traj_idxs = np.asarray(traj_idxs, dtype=np.int64)
        times = np.asarray(times, dtype=np.float32)
        states = [self.get_full_frame_at_time(traj_idx, time) for traj_idx, time in zip(traj_idxs, times)]
        return torch.stack(states, dim=0)

    def get_transition_batch_by_index(self, traj_idxs, start_indices):
        traj_idxs = np.asarray(traj_idxs, dtype=np.int64)
        start_indices = np.asarray(start_indices, dtype=np.int64)
        states = []
        next_states = []
        for traj_idx, start_idx in zip(traj_idxs, start_indices):
            state, next_state = self._build_transition(int(traj_idx), int(start_idx))
            states.append(state)
            next_states.append(next_state)
        return torch.stack(states, dim=0), torch.stack(next_states, dim=0)

    def get_frame(self):
        traj_idx = self.weighted_traj_idx_sample()
        sampled_time = self.traj_time_sample(traj_idx)
        return self.get_frame_at_time(traj_idx, sampled_time)

    def get_full_frame(self):
        traj_idx = self.weighted_traj_idx_sample()
        sampled_time = self.traj_time_sample(traj_idx)
        return self.get_full_frame_at_time(traj_idx, sampled_time)

    def get_full_frame_batch(self, num_frames):
        if self.preload_transitions:
            indices = np.random.choice(self.preloaded_s.shape[0], size=num_frames, replace=False)
            return self.preloaded_s[indices]
        traj_idxs = self.weighted_traj_idx_sample_batch(num_frames)
        times = self.traj_time_sample_batch(traj_idxs)
        return self.get_full_frame_at_time_batch(traj_idxs, times)

    def feed_forward_generator(self, num_mini_batch, mini_batch_size):
        for _ in range(num_mini_batch):
            if self.preload_transitions:
                indices = np.random.choice(self.preloaded_s.shape[0], size=mini_batch_size, replace=False)
                s = self.preloaded_s[indices]
                s_next = self.preloaded_s_next[indices]
            else:
                traj_idxs = self.weighted_traj_idx_sample_batch(mini_batch_size)
                start_indices = self.sample_start_indices(traj_idxs)
                s, s_next = self.get_transition_batch_by_index(traj_idxs, start_indices)
            yield s, s_next

    @property
    def observation_dim(self):
        return self._observation_dim

    @property
    def num_motions(self):
        return len(self.trajectory_names)

    @staticmethod
    def _expand_motion_files(motion_files):
        if isinstance(motion_files, str):
            motion_files = [motion_files]

        expanded = []
        for motion_file in motion_files:
            if any(ch in motion_file for ch in ["*", "?", "["]):
                expanded.extend(sorted(glob.glob(motion_file)))
            elif os.path.isdir(motion_file):
                expanded.extend(sorted(glob.glob(os.path.join(motion_file, "*.json"))))
                expanded.extend(sorted(glob.glob(os.path.join(motion_file, "*.txt"))))
            elif os.path.exists(motion_file):
                expanded.append(motion_file)
            else:
                expanded.extend(AMPLoader._resolve_missing_motion_file(Path(motion_file)))
        return list(dict.fromkeys(expanded))

    @staticmethod
    def _resolve_missing_motion_file(motion_path: Path) -> list[str]:
        parent = motion_path.parent
        if not parent.exists():
            return []

        stem = motion_path.stem
        prefix_matches = [str(path) for path in sorted(parent.glob(f"{stem}*.json"))]
        prefix_matches += [str(path) for path in sorted(parent.glob(f"{stem}*.txt"))]
        if prefix_matches:
            print(f"[WARN] Motion file not found: {motion_path}. Using files that match prefix '{stem}' in {parent}.")
            return prefix_matches

        fallback_matches = [str(path) for path in sorted(parent.glob("*.json"))]
        fallback_matches += [str(path) for path in sorted(parent.glob("*.txt"))]
        if fallback_matches:
            print(f"[WARN] Motion file not found: {motion_path}. Using all motion files available in {parent}.")
            return fallback_matches

        return []

    @staticmethod
    def get_joint_pose(pose):
        return pose[AMPLoader.JOINT_POSE_START_IDX : AMPLoader.JOINT_POSE_END_IDX]

    @staticmethod
    def get_joint_pose_batch(poses):
        return poses[:, AMPLoader.JOINT_POSE_START_IDX : AMPLoader.JOINT_POSE_END_IDX]

    @staticmethod
    def get_joint_vel(pose):
        return pose[AMPLoader.JOINT_VEL_START_IDX : AMPLoader.JOINT_VEL_END_IDX]

    @staticmethod
    def get_joint_vel_batch(poses):
        return poses[:, AMPLoader.JOINT_VEL_START_IDX : AMPLoader.JOINT_VEL_END_IDX]
