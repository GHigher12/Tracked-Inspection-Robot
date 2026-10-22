#!/usr/bin/env bash
# Run once on the Jetson. Preserves the existing password/desktop login policy.
set -euo pipefail
if [[ $EUID -ne 0 ]]; then echo 'Use: sudo bash configure-login-startup.sh nano [baudrate]'; exit 1; fi
if [[ $(uname -m) != aarch64 ]]; then echo 'Run this on the ARM64 Jetson.'; exit 1; fi
account=${1:-nano}
baudrate=${2:-}
[[ $account =~ ^[a-z_][a-z0-9_-]*$ ]] || { echo 'Invalid account'; exit 1; }
case "$baudrate" in ''|9600|19200|38400|57600|115200) ;; *) echo 'Unsupported baudrate'; exit 1;; esac
entry=$(getent passwd "$account") || { echo "Account not found: $account"; exit 1; }
IFS=: read -r login_name ignored account_uid account_gid ignored account_home ignored <<< "$entry"
[[ $account_uid -ne 0 && -d $account_home ]] || { echo 'A normal desktop account is required'; exit 1; }
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
target_dir=/opt/tracked-inspection-robot-offline
[[ -x $source_dir/TrackedInspectionRobot ]] || { echo 'Keep this script inside the full offline application folder'; exit 1; }
mkdir -p "$target_dir"
if [[ $source_dir != "$target_dir" ]]; then cp -a "$source_dir/." "$target_dir/"; fi
chmod 755 "$target_dir/TrackedInspectionRobot" "$target_dir/run.sh" "$target_dir/login-start.sh"

# USB serial does not require changing the NVIDIA on-board UART login service.
state_dir=/var/lib/tracked-inspection-robot
mkdir -p "$state_dir"
usermod -a -G dialout "$account"
# Reuse the old filename so upgrades replace its ttyTHS1 alias rule.
rule=/etc/udev/rules.d/99-tracked-robot-uart.rules
if [[ -f $rule && ! -f $state_dir/99-tracked-robot-uart.rules.before ]]; then
    cp -a "$rule" "$state_dir/99-tracked-robot-uart.rules.before"
fi
cat > "$rule" <<'EOF'
SUBSYSTEM=="tty", KERNEL=="ttyUSB0", GROUP="dialout", MODE="0660", SYMLINK+="robot_rs485"
EOF
udevadm control --reload-rules
udevadm trigger --action=change --subsystem-match=tty
udevadm settle
if [[ ! -e /dev/ttyUSB0 ]]; then
    echo 'NOTE: /dev/ttyUSB0 is currently absent. Connect the USB RS485 adapter and check its kernel driver.'
fi

config_dir="$account_home/.config/tracked-inspection-robot"
autostart_dir="$account_home/.config/autostart"
install -d -m 755 -o "$account_uid" -g "$account_gid" "$account_home/.config" "$config_dir" "$autostart_dir"
profile="$config_dir/startup.json"
profile_arguments=(--prepare-startup-config "$profile")
if [[ -n $baudrate ]]; then profile_arguments+=(--baudrate "$baudrate"); fi
# Bundled Python handles migration; no system Python or online install needed.
"$target_dir/TrackedInspectionRobot" "${profile_arguments[@]}"
desktop="$autostart_dir/tracked-inspection-robot.desktop"
cat > "$desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Tracked Inspection Robot Login Startup
Name[zh_CN]=巡检机器人登录初始化
Exec=/opt/tracked-inspection-robot-offline/login-start.sh
TryExec=/opt/tracked-inspection-robot-offline/TrackedInspectionRobot
Terminal=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=5
EOF
chown "$account_uid:$account_gid" "$profile" "$desktop"
if [[ -f $profile.before ]]; then chown "$account_uid:$account_gid" "$profile.before"; fi
chmod 600 "$profile"
chmod 644 "$desktop"
echo "Configured: sign in to the desktop as $account, then the GUI will open and initialize the robot."
echo "Startup configuration: $profile"
echo 'Custom actions are preserved; edit duration_seconds and motor_speeds in that file.'
echo 'Default: /dev/ttyUSB0, 115200/8N1, forward 5s and reverse 5s, then STOP.'
echo 'No password was stored; desktop login settings were not changed.'
echo 'Initialization runs once per boot. Press T or the STOP button to cancel.'
echo 'Reboot when ready: sudo reboot'
