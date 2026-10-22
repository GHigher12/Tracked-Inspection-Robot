巡检机器人调试软件 — Jetson Ubuntu 18.04 ARM64 真正离线版

此版使用 ARM64 Ubuntu 18.04 环境中的 PyInstaller 4.10 构建。
包含 Python 3.6、Qt、手柄库、串口库、字体及界面资源。
目标设备不需要联网，不需要 apt/pip 安装 Python、Qt 或 pygame。
适用：Ubuntu 18.04 ARM64 Jetson，已能正常使用图形桌面和设备自身驱动。
默认串口 /dev/ttyUSB0；检测补充扫描 Linux 串口设备节点，也可以手动输入路径直接打开。
7 寸屏完整显示：主控制区、日志、示意图和录制区一起等比例缩放，小屏启动自动最大化。
初始化动作可直接编辑 ~/.config/tracked-inspection-robot/startup.json，无需再次打包；见“启动配置说明.md”。

登录桌面后自启动、自动连接 ttyUSB0 并初始化：
   sudo bash configure-login-startup.sh nano
   sudo reboot
保留登录密码；输入密码进入桌面后才自动打开界面并执行正反转各 5 秒。
不修改自动登录设置、不存储密码。初始化期间 T / 停止按钮可中止。
完整步骤、速度表、波特率、日志与关闭方法见“登录后自启动说明.md”。

方法一：解压后直接运行
1. 将离线 tar.gz 复制到 Jetson，例如用户主目录。
2. 解压后进入 robot 文件夹。
3. 在该文件夹的终端执行：
   ./run.sh
   # 或直接执行 ./TrackedInspectionRobot
4. 必须保留整个文件夹，不能只复制其中的二进制文件。

方法二：离线安装到当前用户并添加应用菜单
在同一文件夹运行：
   bash install.sh
安装到 ~/.local/opt/TrackedInspectionRobot-offline-1.0.0，不会访问网络。
之后从应用菜单打开“巡检机器人调试软件（离线版）”。

方法三：使用离线 deb 安装包
将 tracked-inspection-robot-offline_1.0.0_arm64.deb 复制到 Jetson：
   sudo dpkg -i ./tracked-inspection-robot-offline_1.0.0_arm64.deb
   tracked-inspection-robot-offline
不需要 sudo apt install，也不需要网络。

串口权限（若没有权限）：
   sudo usermod -a -G dialout "$USER"
注销桌面再登录一次。此命令不需要网络。
USB 转串口硬件仍需已被 Jetson 的内核/驱动识别。
请使用普通用户运行图形界面，不要 sudo ./run.sh。

操作：
检测串口 → 打开机器人串口 → 按原方式操作并发送指令。
录制：开始录制 → 运动并发送指令 → 结束录制 → 保存录制。
生成 forward.json（正向）和 return.json（倒序反向）。
播放/回退从当前位置开始；停止按钮、T 键和手柄停止键可中止。
加载录制用于打开以前保存的一组动作文件。
按速度和时间回退，没有位置反馈，不能保证精确回原点。
默认录制目录：~/.local/share/tracked-inspection-robot/recordings。

检查程序资源（不打开机器人串口）：
   ./run.sh --self-check "$HOME/robot-offline-check.json"

验证：在 ARM64 仿真下构建，并使用不安装 Python/Qt、断开网络命名空间的
干净 Ubuntu 18.04 根文件系统执行打包后的程序资源检查。
尚未在实际 Jetson 上验证图形桌面、手柄和机器人串口。

卸载用户安装版：删除上述 ~/.local/opt 中的应用目录、
~/.local/bin/tracked-inspection-robot-offline 和
~/.local/share/applications/tracked-inspection-robot-offline.desktop。
卸载 deb 版：sudo dpkg -r tracked-inspection-robot-offline。
录制文件保存在单独的用户数据目录，卸载不会删除它们。
