# 安装指南（Installation Guide）

## 测试环境

本项目已在以下环境中完成测试：

* 操作系统：Ubuntu 24.04.2 LTS
* Python：3.12.3
* uv：0.11.16
* Git LFS：已启用
* VS Code
* WSL2

---

## 1. 安装 uv

检查系统是否已安装 uv：

```bash
uv --version
```

如果未安装，请执行：

```bash
curl -LsSf https://astral.sh/uv/install.sh -o uv-install.sh
sh uv-install.sh
```

安装完成后验证：

```bash
uv --version
```

---

## 2. 安装 Git LFS

检查系统是否已安装 Git LFS：

```bash
git lfs version
```

如果未安装，请执行：

```bash
sudo apt update
sudo apt install git-lfs -y
git lfs install
```

安装完成后验证：

```bash
git lfs version
```

---

## 3. 克隆仓库

下载项目代码：

```bash
git clone <repository_url>
```

进入项目目录：

```bash
cd <repository_name>
```

---

## 4. 下载 Git LFS 文件

进入项目目录后执行：

```bash
git lfs pull
```

该命令用于下载项目中通过 Git LFS 管理的大文件资源。

---

## 5. 同步 Python 环境

执行：

```bash
uv sync
```

该命令会自动创建项目虚拟环境（`.venv`）并安装项目所需的全部 Python 依赖。

---

## 6. 安装 Tkinter

OpenGL Viewer 运行需要 Tkinter 支持。

对于 Ubuntu 24.04（Python 3.12）：

```bash
sudo apt install python3.12-tk -y
```

---

## 常见问题

### python: command not found

Ubuntu 24.04 默认使用 `python3`：

```bash
python3 --version
```

---

### uv: command not found

如果安装完成后仍然无法使用 uv，请重新打开终端。

如问题仍然存在，可执行：

```bash
source ~/.bashrc
```

---

### Git LFS 文件未下载

请确认执行：

```bash
git lfs pull
```

否则可能出现模型、配置文件或资源文件缺失的问题。

---

### Tkinter 未安装

如果启动界面时报错，请执行：

```bash
sudo apt install python3.12-tk -y
```

---

### uv sync 失败

请确认：

```bash
uv --version
```

能够正常显示版本号。

---