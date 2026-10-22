#!/usr/bin/env bash
# Run while the build's temporary ARM64 binfmt handler is registered.
set -euo pipefail
project=${1:?}
bundle=${2:?}
testroot=/var/tmp/tracked-robot-offline-arm64/clean-runtime-root
mkdir -p "$testroot"
if [[ ! -f "$testroot/etc/os-release" ]]; then
    tar --numeric-owner -xzf "$project/build/jetson-offline/downloads/ubuntu-base-18.04.5-base-arm64.tar.gz" -C "$testroot"
fi
if [[ -e "$testroot/usr/bin/python3" ]]; then echo 'Clean runtime unexpectedly contains Python'; exit 1; fi
mkdir -p "$testroot/bundle" "$testroot/proc" "$testroot/dev"
cleanup() {
    mountpoint -q "$testroot/bundle" && umount "$testroot/bundle" || true
    mountpoint -q "$testroot/proc" && umount "$testroot/proc" || true
    mountpoint -q "$testroot/dev" && umount "$testroot/dev" || true
}
trap cleanup EXIT
mount --bind "$bundle" "$testroot/bundle"
mount --bind /dev "$testroot/dev"
mount -t proc proc "$testroot/proc"
unshare --net timeout 180 chroot "$testroot" /usr/bin/env -i \
    HOME=/root PATH=/usr/bin:/bin LC_ALL=C.UTF-8 \
    /bundle/TrackedInspectionRobot --self-check /tmp/offline-self-check.json
python3 - "$testroot/tmp/offline-self-check.json" "$bundle/offline-self-check.json" <<'PY'
import json,sys
from pathlib import Path
report=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
assert report['frozen'] and report['qss_files_present'] and report['robot_image_present']
assert report['recordings_directory_writable'] and not report['serial_opened']
report.update({'clean_ubuntu_18_04_without_python_or_qt':True,
               'network_namespace_disconnected':True,'execution_architecture':'ARM64 under QEMU',
               'jetson_hardware_tested':False})
Path(sys.argv[2]).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
PY
