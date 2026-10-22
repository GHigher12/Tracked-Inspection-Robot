巡检机器人调试软件 — Windows 64 位免安装版
版本 1.0.0

适用：Windows 10/11，64 位。
直接双击 TrackedInspectionRobot.exe；无需安装 Python 或配置虚拟环境。
首次启动需要解压内置运行库，请稍等几秒。
机器人的 USB 转串口驱动仍由对应硬件提供。

使用：检测串口 → 选择真实机器人端口 → 打开串口。
COM1、COM2 等若标注“虚拟串口”，只有配置到真实设备才会控制机器人。
窗口可最大化，控制区、图片和日志会自动调整。
小窗口等比例缩放整个界面，主控制区、日志、示意图和录制按钮同时显示。
串口下拉框允许直接输入 COM 口，不再要求先检测到才能打开。

录制：开始录制 → 按原方式发送运动指令 → 结束录制 → 保存录制。
保存生成 forward.json（正向）和 return.json（倒序反向）。
播放执行正向动作，回退执行反向动作；加载录制用于重新打开已有文件。
原停止按钮、T 键和手柄停止键都可中止回放，无新增快捷键。
现协议只有速度和方向，无位置反馈，按速度和时间回退不能保证精确回原点。

默认录制位置：%LOCALAPPDATA%\TrackedInspectionRobot\recordings
保存时也可以自行选择目录；请保留同一组 forward.json 和 return.json。
旧版本项目目录 recordings 中的文件仍可通过“加载录制”打开。

删除 exe 即可移除程序；录制文件保留在用户目录中。
如需检查程序资源，可在终端执行：
  TrackedInspectionRobot.exe --self-check "%TEMP%\robot-self-check.json"
