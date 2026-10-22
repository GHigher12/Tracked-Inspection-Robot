#!/usr/bin/env bash
# User-local installation: no apt, pip, downloads, or network access.
set -euo pipefail
if [[ "$(uname -m)" != "aarch64" ]]; then echo 'This is an ARM64 Jetson application.'; exit 1; fi
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
target_dir="$HOME/.local/opt/TrackedInspectionRobot-offline-1.0.0"
mkdir -p "$target_dir" "$HOME/.local/share/applications" "$HOME/.local/bin"
if [[ "$source_dir" != "$target_dir" ]]; then cp -a "$source_dir/." "$target_dir/"; fi
chmod +x "$target_dir/TrackedInspectionRobot" "$target_dir/run.sh"
ln -sfn "$target_dir/run.sh" "$HOME/.local/bin/tracked-inspection-robot-offline"
cat > "$HOME/.local/share/applications/tracked-inspection-robot-offline.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Tracked Inspection Robot (Offline)
Name[zh_CN]=巡检机器人调试软件（离线版）
Exec="$target_dir/run.sh"
Icon=$target_dir/icon.png
Terminal=false
Categories=Science;Development;
StartupNotify=true
EOF
echo "Offline installation complete: $target_dir"
echo 'Launch from Applications, or run:'
echo "  $target_dir/run.sh"
if ! id -nG | tr ' ' '\n' | grep -qx dialout; then
    echo 'For serial access, run once (no internet needed), then log out and back in:'
    echo '  sudo usermod -a -G dialout "$USER"'
fi
