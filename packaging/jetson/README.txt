巡检机器人调试软件 — NVIDIA Jetson / Ubuntu 18.04 ARM64
版本 1.0.0

适用：aarch64 的 Jetson，Ubuntu 18.04，系统 Python 3.6，已安装图形桌面。
不需要 CUDA。此包通过 apt 安装系统 Python、PyQt5、pyserial 和中文字体。
手柄库 pygame 2.1.2 已内置对应 Python 3.6 的 ARM64 官方 wheel，无需现场编译。
这不是 Windows exe，也不是完全脱离系统库的 ARM 二进制。

安装：
1. 把整个 tar.gz 复制到 Jetson，在终端解压：
   tar -xzf TrackedInspectionRobot-Jetson-Ubuntu18.04-arm64-1.0.0.tar.gz
2. 在解压目录中运行：
   bash install.sh
3. 安装需要联网和 sudo 密码；安装器自动处理依赖并将当前用户加入 dialout。
4. 注销桌面再登录一次，使串口权限生效。
5. 在应用菜单查找“巡检机器人调试软件”，或在终端运行：
   tracked-inspection-robot

也可单独安装 deb：
   sudo apt update
   sudo apt install ./tracked-inspection-robot_1.0.0_arm64.deb
   sudo usermod -a -G dialout "$USER"
   # 注销再登录

若提示找不到 python3-pyqt5 等包，先启用 Ubuntu universe：
   sudo add-apt-repository universe
   sudo apt update
   bash install.sh
若 Ubuntu 18.04 的软件源不可用，需要先修复该设备的软件源，再运行安装器。

使用：先检测并打开真实机器人串口，再操作运动。
录制：开始录制 → 按原方式发送运动指令 → 结束录制 → 保存录制。
保存生成 forward.json、return.json；播放正向执行，回退倒序反向执行。
“加载录制”用于打开先前保存的一组文件。
停止按钮、T 键和手柄停止键可中止回放；无新增快捷键。
现协议只有速度和方向，无位置反馈，按速度和时间回退不能保证精确回原点。
窗口可最大化，界面随窗口调整。

默认录制位置：~/.local/share/tracked-inspection-robot/recordings
程序位置：/opt/tracked-inspection-robot
不要用 sudo 启动图形界面。连接手柄后可勾选“手柄控制”。

安装后可运行界面资源检查（不会打开机器人串口）：
   tracked-inspection-robot --self-check "$HOME/robot-self-check.json"

卸载：sudo apt remove tracked-inspection-robot
卸载不会删除用户目录中的录制文件。

验证范围：安装包结构和 Python 3.6 语法在构建机检查。
最终图形显示、USB/串口驱动和手柄需在实际 Jetson 上确认。
此包固定为 Ubuntu 18.04 / Python 3.6，不能直接安装到 Python 3.8/3.10 系统。
