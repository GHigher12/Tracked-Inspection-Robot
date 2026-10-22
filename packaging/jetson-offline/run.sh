#!/bin/sh
app_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export LC_ALL=C.UTF-8
exec "$app_dir/TrackedInspectionRobot" "$@"
