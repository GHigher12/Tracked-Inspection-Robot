#!/bin/sh
# Runs as the logged-in desktop user, with the desktop's DISPLAY and XAUTHORITY.
set -eu
app_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
profile="${XDG_CONFIG_HOME:-$HOME/.config}/tracked-inspection-robot/startup.json"
log_dir="${XDG_DATA_HOME:-$HOME/.local/share}/tracked-inspection-robot"
umask 077
mkdir -p "$log_dir"
exec "$app_dir/run.sh" --startup-config "$profile" >> "$log_dir/login-startup.log" 2>&1
