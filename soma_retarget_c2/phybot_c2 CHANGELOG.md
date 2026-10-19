# phybot_c2 CHANGELOG

## 概述

本文档记录将 PhyBot C2 集成至 Soma Retargeter 过程中所新增与修改的内容，供后续维护与开发参考。

---

# 1. 新增 phybot_c2 机器人模型

新增目录：

```text
assets/robots/phybot_c2
```

包含：

* XML 模型
* Mesh 资源
* URDF（如有）
* Config 文件

用途：

作为 MuJoCo 仿真与 Retarget 的目标机器人模型。

---

# 2. 修改 XML 配置

## 2.1 修改机器人初始姿态

原始 XML 配置：

```xml
<body name="torso" pos="0 -0.0 0.3" euler="0 1.5708 0">
```

其中：

```xml
euler="0 1.5708 0"
```

会导致机器人以水平姿态朝向地面。

修改为：

```xml
euler="0 0 0"
```

后，机器人可以以直立姿态显示。

---

## 2.2 修改机器人初始高度

机器人调整为直立后，原始高度：

```xml
pos="0 -0.0 0.3"
```

会导致双脚埋入地面。

因此修改为：

```xml
pos="0 -0.0 0.72"
```

最终配置如下：

```xml
<body name="torso" pos="0 -0.0 0.72" euler="0 0 0">
```

修改后机器人能够大致站立于地面之上。

注意：

当前高度值为根据 MuJoCo Viewer 观察结果手动调整，并非通过精确几何计算获得，因此无法保证机器人脚底与地面完全接触。

后续若需要更精确的站立高度，建议根据 Foot Link 或 Foot Collision Geometry 的最低点重新计算 Root Body 的 Z 轴位置。

---

## 2.3 修改 Solver 设置

原始 XML 配置：

```xml
<option solver="PGS"/>
```

由于当前使用的 MuJoCo 版本与 Soma Retargeter 版本不支持 PGS Solver，因此会出现兼容性问题。

修改为：

```xml
<option solver="CG"/>
```

修改后可正常运行：

* MuJoCo Viewer
* Pose Optimizer
* BVH Converter
* Retarget 流程

注意：

当前环境仅支持：

```text
CG
Newton
```

两种 Solver。

本项目最终采用：

```xml
<option solver="CG"/>
```

作为默认配置。

---

# 3. 新增 Retarget Config

新增文件：

```text
soma_retargeter/configs/phybot_c2/
soma_to_phybot_c2_retargeter_config.json
```

用途：

建立人体骨架与 PhyBot C2 骨架之间的映射关系。

主要映射内容包括：

```text
Hips  → Robot Torso
Legs  → Robot Legs
Arms  → Robot Arms
```

具体映射关系请参考对应 JSON 文件。

---

# 4. 新增 Pose Pair

新增目录：

```text
soma_retargeter/configs/phybot_c2/pose_pairs
```

新增姿态：

```text
t_pose
natural_down
both_elbows_down
squat
```

用途：

为 Pose Optimizer 提供人体与机器人骨架比例优化所需的参考姿态。

---

# 5. 已知问题

## 中文界面乱码

部分 Ubuntu 环境缺少中文字体时：

* 按钮可能显示乱码
* 提示信息可能显示乱码

此问题仅影响界面显示，不影响：

* Pose Optimizer
* Retarget
* CSV 导出

可通过安装以下字体解决：

```bash
sudo apt install fonts-noto-cjk
```

安装完成后重新启动程序即可。

---

# 6. 验证流程

完成集成后建议依次验证：

```text
Pose Optimizer
    ↓
Pose Pair
    ↓
Viewer Retarget
    ↓
Headless Retarget
    ↓
CSV 导出
```

确认：

* Human 与 Robot 可以同步运动
* CSV 可以正常导出
* 关节方向符合预期
* 动作与人体动作基本一致

---

