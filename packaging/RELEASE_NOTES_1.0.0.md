# 巡检机器人调试软件 1.0.0

支持 Windows x64 和 Jetson Ubuntu 18.04 ARM64。

## 更新内容

- 动作录制、保存、加载、播放和倒序反向回退，生成 `forward.json`、`return.json`。
- 串口枚举补充 Linux 设备节点扫描和 Windows 虚拟串口映射；支持手动输入串口路径，Linux 默认 `/dev/ttyUSB0`。
- 7 寸屏完整布局：主控制区、机器人示意图、日志和录制区统一等比例缩放，小屏自动最大化。
- Jetson 手动输入密码登录桌面后，自启动 GUI、打开串口并初始化；配置长期串口权限。
- 初始化动作、各电机速度和持续时间通过独立 `startup.json` 配置，无需重新打包；升级保留已有自定义动作。
- 初始化和回放期间保留停止按钮、T 键和手柄停止键，并屏蔽其他运动输入。

## 下载文件

| 文件 | 用途 |
| --- | --- |
| `robot.tar.gz` | Jetson Ubuntu 18.04 ARM64 离线版，解压得到 `robot/` |
| `tracked-inspection-robot-offline_1.0.0_arm64.deb` | 同一 Jetson 离线版的 Debian 安装包 |
| `TrackedInspectionRobot.exe` | Windows 10/11 x64 免安装程序 |
| `TrackedInspectionRobot-Windows-x64-1.0.0.zip` | Windows 程序、使用说明及启动配置示例 |
| `startup.example.json` | Jetson 初始化配置示例 |
| `SHA256SUMS.txt` | 发布附件的 SHA256 校验值 |

Windows 和 Jetson 离线版均包含运行所需的 Python、Qt 和界面资源；设备仍需正常的图形桌面及硬件驱动。
源码自动生成的 ZIP/TAR 为项目源码，直接运行请下载上表中的程序或离线包。

## Jetson 安装与登录自启动

先停止运动并退出旧程序，将 `robot.tar.gz` 复制到 Jetson，再执行：

```bash
tar -xzf robot.tar.gz
cd robot
sudo bash configure-login-startup.sh nano
```

如需调整初始化，在重启前编辑：

```text
/home/nano/.config/tracked-inspection-robot/startup.json
```

每一步的 `duration_seconds` 为持续秒数，`motor_speeds` 指定旋转、左侧、右侧、行走和升降电机速度。
默认初始化会驱动机器人：行走/升降 +50、左右 +10 同时 5 秒，随后全部反向 5 秒并停止。
保存配置后 `sudo reboot`，输入账户密码进入桌面后开始自动流程。同一次开机只尝试一次初始化运动。
只手动运行 GUI：在解压目录执行 `./run.sh`，不触发自动初始化。

文档：[登录自启动](https://github.com/GHigher12/Tracked-Inspection-Robot/blob/1.0.0/packaging/jetson-offline/登录后自启动说明.md) · [启动配置](https://github.com/GHigher12/Tracked-Inspection-Robot/blob/1.0.0/packaging/jetson-offline/启动配置说明.md)。

## 构建与运行范围

- Windows exe 已完成打包后的界面资源检查；导出了 1024×600、800×480 完整布局预览。
- Jetson 版使用 Ubuntu 18.04 ARM64、Python 3.6 和 PyInstaller 4.10 构建；已在未安装 Python/Qt、断网的 ARM64 仿真环境中运行资源检查。
- 尚未在真实 Jetson、串口电机或手柄上验证；本次发布上传未重新运行测试或机器人动作。
- 现有协议没有位置反馈，按速度和时间反向回退不等同于精确位置归零。
