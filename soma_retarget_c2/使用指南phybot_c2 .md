# phybot_c2 使用指南

## 文档目的

本文档说明如何使用 Soma Retargeter 对 PhyBot C2 机器人进行动作重定向（Motion Retargeting），包括 Pose Optimizer 使用方法、配置优化流程、Retarget 流程以及常见问题排查。

本文档不包含环境安装说明。

---

# 1. 相关文件位置

PhyBot C2 的模型文件（config、mesh、URDF、XML 等）位于：

```text
assets/robots/phybot_c2
```

主要 Retarget 配置文件位于：

```text
soma_retargeter/configs/phybot_c2
```

其中包括：

* `soma_to_phybot_c2_retargeter_config.json`：人体骨架与机器人骨架映射配置。
* `soma_to_phybot_c2_scaler_config.json`：Pose Optimizer 生成的缩放配置。

PhyBot C2 的 Pose Pair 文件位于：

```text
soma_retargeter/configs/phybot_c2/pose_pairs
```

Pose Optimizer 与 Retarget 工具位于：

```text
app/
```

---

# 2. 启动 Pose Optimizer

执行：

```bash
uv run ./app/pose_optimizer_ui.py --viewer gl --robot phybot_c2
```

成功启动后会出现：

* MuJoCo Viewer
* Pose Optimizer UI

---

# 3. 确认注册状态

右侧状态栏应显示：

```text
MJCF/XML            已准备
Retargeter link map 已准备
Scaler config       已准备
BVH converter       已准备
机器人 pose pair    已准备
```

若出现未准备状态，请检查：

* XML 路径
* Pose Pair 注册
* Retarget Config
* Scaler Config

是否存在且路径正确。

---

# 4. T-Pose 检查

T-Pose 是整个 Retarget 系统的重要基准。

确认：

* 身体直立
* 双脚着地
* 左右对称
* 手臂位置符合预期

若 T-Pose 不正确，可能导致：

* 动作倾斜
* 关节方向错误
* Retarget 失真

---

# 5. Pose Pair 配置

Pose Pair 用于优化机器人骨架比例。

建议至少建立以下姿态：

```text
t_pose
natural_down
both_elbows_down
squat
```

Pose Pair 数量越多：

* 优化结果越稳定
* 关节映射越准确

建议至少建立 4～6 组姿态。

---

# 6. 执行配置优化

当右侧显示：

```text
机器人 pose pair：已准备
```

即可点击：

```text
开始优化配置
```

系统将自动更新：

```text
soma_retargeter/configs/phybot_c2/soma_to_phybot_c2_scaler_config.json
```

该文件将在后续 Retarget 时自动使用。

---

# 7. Scaler Config 备份

每次重新执行：

```text
开始优化配置
```

都有可能覆盖原有优化结果。

建议备份：

```bash
cp soma_retargeter/configs/phybot_c2/soma_to_phybot_c2_scaler_config.json \
   soma_retargeter/configs/phybot_c2/scaler_config_backup.json
```

---

# 8. 执行 Retarget

## 8.1 使用 Viewer 模式验证 Retarget

启动 BVH Converter：

```bash
uv run ./app/bvh_to_csv_converter.py --viewer gl --robot phybot_c2
```

首次运行时会自动生成：

```text
soma_retargeter/configs/phybot_c2/phybot_c2_bvh_to_csv_converter_config.json
```

程序启动后：

1. 选择人体动作。
2. 点击「BVH Motion: Load」加载 BVH。
3. 确认 Human 与 Robot 模型正常显示。
4. 播放动作，确认 Human 与 Robot 可以同步运动。
5. 若 Human 与 Robot 能同步运动，则说明 Retarget 流程基本正常。

Viewer 模式主要用于验证动作效果，不一定会自动导出 CSV。

若 Human 动作正常但 Robot 动作异常，请优先检查：

* soma_to_phybot_c2_retargeter_config.json
* Joint Axis 设置
* 机器人自由度（DOF）是否足够
* T-Pose 是否正确

而不是重新执行 Pose Optimizer。

---

## 8.2 使用 Headless 模式批量导出 CSV

确认 Viewer 模式正常后，执行：

```bash
uv run ./app/bvh_to_csv_converter.py --viewer null --robot phybot_c2
```

程序会读取自动生成的 converter config，并将 `import_folder` 中的 `.bvh` 文件批量转换为 CSV，输出到 `export_folder`。

配置文件位置：

```text
soma_retargeter/configs/phybot_c2/phybot_c2_bvh_to_csv_converter_config.json
```

示例：

```json
{
    "import_folder": "assets/motions/bvh",
    "export_folder": "assets/motions/phybot_c2-export"
}
```

实际 CSV 输出位置以 `export_folder` 配置为准。

---

# 9. 验证 Retarget 结果

播放生成的 CSV 后，确认：

* 身体保持直立
* 双脚正常接触地面
* 手脚方向正确
* 动作与原始人体动作一致

若出现：

* 手脚反向
* 身体翻转
* 动作失真
* 脚穿过地面

请优先检查：

* Link Mapping
* Joint Axis
* T-Pose

而不是重新生成 Scaler Config。

---

# 10. 注意事项

## 中文界面显示问题

部分版本的 Pose Optimizer 使用中文界面。

若在 Ubuntu 英文系统或未安装中文字体的环境下运行，部分按钮、菜单或提示信息可能出现乱码或无法正常显示中文。

此问题仅影响界面显示，不影响：

* Pose Optimizer 功能
* 配置优化结果
* Retarget 流程
* CSV 输出结果

若出现乱码，建议根据按钮位置和功能进行操作，而不要完全依赖按钮文字内容。

如需正常显示中文界面，可安装 Noto CJK 字体：

```bash
sudo apt install fonts-noto-cjk
```

安装完成后重新启动程序即可。

---

# 版本信息

Robot Name：

```text
phybot_c2
```

适用项目：

```text
Soma Retargeter
PhyBot C2 Integration
```
