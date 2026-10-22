# 可执行程序与安装包

构建结果位于项目 `dist/`，均包含动作录制、播放、回退、串口检测和窗口自适应布局。

可直接在 [GitHub Releases 1.0.0](https://github.com/GHigher12/Tracked-Inspection-Robot/releases/tag/1.0.0) 下载已构建的 Windows 程序和 Jetson 离线包；构建目录中的可执行文件不提交到源码仓库。

| 文件 | 平台 | 使用方式 |
| --- | --- | --- |
| `robot.tar.gz` | Jetson / Ubuntu 18.04 / ARM64 | PyInstaller 离线版，解压进入目录执行 `./run.sh`，不安装 Python/Qt |
| `tracked-inspection-robot-offline_1.0.0_arm64.deb` | 同上 | `sudo dpkg -i` 离线安装，不联网 |
| `custom-startup/TrackedInspectionRobot.exe` | Windows 10/11 x64 | 直接双击，无需 Python |
| `custom-startup/TrackedInspectionRobot-Windows-x64-1.0.0.zip` | Windows 10/11 x64 | exe 与使用说明的分发压缩包 |
| `tracked-inspection-robot_1.0.0_arm64.deb` | Jetson / Ubuntu 18.04 / ARM64 / Python 3.6 | apt 安装，提供应用菜单入口 |
| `TrackedInspectionRobot-Jetson-Ubuntu18.04-arm64-1.0.0.tar.gz` | 同上 | deb、一键安装脚本与使用说明 |

## Windows

复制 exe 到目标电脑并双击。运行库、图片与 QSS 已内置。首次启动需要几秒钟展开运行库。
真实 USB 转串口设备仍需其硬件驱动。识别到虚拟 COM 口，不代表已连接真实机器人。

## Jetson Ubuntu 18.04 离线版

### 输入密码登录后自动连接并初始化

解压最新 OFFLINE 包，在解压目录执行 `sudo bash configure-login-startup.sh nano`，然后 `sudo reboot`。
保留密码登录，进入桌面后自动打开 GUI、连接固定 `/dev/ttyUSB0`（默认 115200/8N1）。
行走/升降 +50、左/右 +10 同时 5 秒，随后全部反向 5 秒并停止；旋转始终 0。
同一次开机只尝试一次运动，T / 停止按钮可取消。脚本配置 USB 串口权限和 ttyUSB0 别名，不再修改板载 UART 登录服务。
详见 [登录后自启动说明](jetson-offline/登录后自启动说明.md)。该行为仅适用于更新后的 OFFLINE 包。

无网络设备使用`robot.tar.gz` 压缩包，或 `tracked-inspection-robot-offline` deb。它们包含 ARM64 Python 3.6、Qt 5.9.5、手柄库、字体及界面资源，由目标架构环境中的 PyInstaller 4.10 构建。

```bash
tar -xzf robot.tar.gz
cd robot
./run.sh
```

必须保留整个目录。也可以在同一目录执行 `bash install.sh`，离线复制到当前用户目录并添加应用菜单入口；不调用 apt、pip 或任何下载命令。

离线 deb 的安装方式：

```bash
sudo dpkg -i ./tracked-inspection-robot-offline_1.0.0_arm64.deb
tracked-inspection-robot-offline
```

串口权限可通过 `sudo usermod -a -G dialout "$USER"` 设置，之后注销再登录，同样不需要联网。设备应已有可正常使用的图形桌面及设备驱动。无须安装 Python 或 Qt。

此版已在 ARM64 仿真环境中构建，并放入未安装 Python/Qt 的干净 Ubuntu 18.04 根文件系统，在断开的网络命名空间中运行打包后资源自检。182 个 ELF 文件均为 AArch64，直接链接的依赖除系统 glibc 外均已提供。实机的图形桌面、USB/串口和手柄仍需在 Jetson 上确认。报告：`dist/jetson-offline-self-check.json`。

构建机需要联网准备输入，但生成的程序运行、安装均不需要联网。构建脚本与锁定下载见 `packaging/jetson-offline/`；Windows/WSL 重建：

```powershell
.\.venv\Scripts\python.exe packaging\jetson-offline\prepare_downloads.py
wsl -d Ubuntu -u root -- bash /mnt/e/04_Python_Files/Tracked-Inspection-Robot/packaging/jetson-offline/setup_arm64_build.sh /mnt/e/04_Python_Files/Tracked-Inspection-Robot
```

将上述路径替换为自己的项目路径。构建会在 WSL 的 `/var/tmp/tracked-robot-offline-arm64` 创建隔离环境，临时注册 ARM64 仿真并在结束时注销，不会在目标 Jetson 上安装编译工具。

## Jetson Ubuntu 18.04 原依赖安装版

把 tar.gz 复制到设备，解压并安装：

```bash
mkdir -p ~/robot-installer
tar -xzf TrackedInspectionRobot-Jetson-Ubuntu18.04-arm64-1.0.0.tar.gz -C ~/robot-installer
cd ~/robot-installer
bash install.sh
```

安装需要联网和 sudo 密码。脚本通过 apt 安装系统 Qt、串口库与中文字体，并将当前用户加入 `dialout`。注销再登录后，在应用菜单搜索“巡检机器人调试软件”，或执行 `tracked-inspection-robot`。请用普通用户启动图形界面。

Ubuntu 18.04 的官方 ARM64 仓库没有 `python3-pygame`。此安装包已内置来自官方 PyPI 的 pygame 2.1.2、CPython 3.6、manylinux2014 aarch64 wheel；来源与 SHA256 固定在 [vendor-lock.json](jetson/vendor-lock.json)，构建时会校验。没有从 Windows 复制任何运行库给 Jetson，也不需要在设备上编译手柄库。该包限定系统 Python 3.6，不用于 Ubuntu 20.04/22.04。

若 apt 无法找到 `python3-pyqt5`，先开启 Ubuntu `universe` 仓库；若旧设备软件源失效，先修复设备的软件源。详情见安装压缩包中的 `README.txt`。

单独安装 deb 也可以：

```bash
sudo apt update
sudo apt install ./tracked-inspection-robot_1.0.0_arm64.deb
sudo usermod -a -G dialout "$USER"
# 注销再登录
tracked-inspection-robot
```

## 录制文件

- Windows 默认：`%LOCALAPPDATA%\TrackedInspectionRobot\recordings`。
- Jetson 默认：`~/.local/share/tracked-inspection-robot/recordings`。
- 保存时可选择其他目录。每次保存生成同一文件夹中的 `forward.json` 和 `return.json`。
- 旧版项目 `recordings/` 中的数据保留，可通过“加载录制”手动选取。
- 卸载或删除程序不会删除用户录制文件。

## 重新构建

Windows 构建环境需要 Python 3.11 x64，以及 `requirements.txt` 和 `requirements-build.txt` 中的依赖：

```powershell
.\packaging\build_windows.ps1
```

构建脚本会运行打包后的 exe 进行资源自检，并生成 `dist/windows-self-check.json`。更新图片资源时，应生成 `Joy/robot_resources.py`，避免与 Linux 标准库的 `resource` 模块重名。

Jetson 包可在 Linux 主机上构建；Windows 主机使用已安装的 WSL Ubuntu：

```powershell
.\.venv\Scripts\python.exe packaging\build_jetson.py
```

需要联网下载固定版本 ARM64 wheel（后续命中 `build/vendor` 缓存），以及 Linux/WSL 中的 `dpkg-deb`。本机无需 ARM CPU，因为包内 Python 源码不需要编译，ARM64 原生手柄运行库使用已发布的官方 wheel。

## 检查范围

Windows 已实际运行 exe 的界面资源检查，验证内置 QSS、图片、录制按钮和用户目录写入，不打开机器人串口。仓库包含录制、反向顺序、停止、文件保存、窗口缩放与虚拟串口枚举的测试源文件；发布上传阶段未重新运行测试。

Jetson 包检查 Debian 元数据、安装路径、可执行权限和源码的 Python 3.6 语法；ARM64 wheel 校验 SHA256 与 ELF 架构。没有在实际 Jetson 上运行，实际图形显示、串口和手柄仍需设备上确认。安装后可运行：

```bash
tracked-inspection-robot --self-check "$HOME/robot-self-check.json"
```

现有协议为速度/方向指令，没有位置反馈；按相反方向和相同时长回退不能保证精确回到原点。
