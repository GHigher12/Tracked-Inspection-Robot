#!/usr/bin/env bash
# Host-side WSL/Linux helper. Requires root only for the isolated ARM64 chroot.
set -euo pipefail
project=${1:?Pass the project path in Linux format}
workspace=/var/tmp/tracked-robot-offline-arm64
rootfs=$workspace/bionic-root
tools=$workspace/tools
downloads=$project/build/jetson-offline/downloads
mkdir -p "$workspace" "$rootfs" "$tools"
if [[ $EUID -ne 0 ]]; then echo 'Run this build helper as root.'; exit 1; fi
if [[ ! -x "$tools/usr/bin/qemu-aarch64" ]]; then
    dpkg-deb -x "$downloads/qemu-user_10.2.1+ds-1ubuntu3_amd64.deb" "$tools"
fi
if [[ ! -f "$rootfs/etc/os-release" ]]; then
    tar --numeric-owner -xzf "$downloads/ubuntu-base-18.04.5-base-arm64.tar.gz" -C "$rootfs"
fi
registered=0
if [[ ! -e /proc/sys/fs/binfmt_misc/tracked-robot-aarch64 ]]; then
    printf '%s:%s:CF\n' ':tracked-robot-aarch64:M::\x7fELF\x02\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x02\x00\xb7\x00:\xff\xff\xff\xff\xff\xff\xff\x00\xff\xff\xff\xff\xff\xff\xff\xff\xfe\xff\xff\xff' "$tools/usr/bin/qemu-aarch64" > /proc/sys/fs/binfmt_misc/register
    registered=1
fi
cleanup() {
    mountpoint -q "$rootfs/wheelhouse" && umount "$rootfs/wheelhouse" || true
    mountpoint -q "$rootfs/proc" && umount "$rootfs/proc" || true
    mountpoint -q "$rootfs/dev" && umount "$rootfs/dev" || true
    if [[ $registered -eq 1 ]]; then echo -1 > /proc/sys/fs/binfmt_misc/tracked-robot-aarch64 || true; fi
}
trap cleanup EXIT
mkdir -p "$rootfs/dev" "$rootfs/proc" "$rootfs/wheelhouse" "$rootfs/opt/robot-source"
mountpoint -q "$rootfs/dev" || mount --bind /dev "$rootfs/dev"
mountpoint -q "$rootfs/proc" || mount -t proc proc "$rootfs/proc"
mountpoint -q "$rootfs/wheelhouse" || mount --bind "$downloads" "$rootfs/wheelhouse"
rm -f -- "$rootfs/etc/resolv.conf"
cp -L /etc/resolv.conf "$rootfs/etc/resolv.conf"
cat > "$rootfs/etc/apt/sources.list" <<'SOURCES'
deb http://mirrors.aliyun.com/ubuntu-ports bionic main universe
deb http://mirrors.aliyun.com/ubuntu-ports bionic-updates main universe
deb http://mirrors.aliyun.com/ubuntu-ports bionic-security main universe
SOURCES
printf '#!/bin/sh\nexit 101\n' > "$rootfs/usr/sbin/policy-rc.d"
chmod 755 "$rootfs/usr/sbin/policy-rc.d"
cat > "$rootfs/etc/apt/apt.conf.d/99robot-build" <<'APT'
Acquire::Retries "2";
Acquire::http::Timeout "30";
APT::Install-Recommends "false";
APT::Install-Suggests "false";
APT
chroot "$rootfs" /bin/uname -m
if [[ ! -f "$rootfs/opt/robot-build/.dependencies-ready" ]]; then
    chroot "$rootfs" /usr/bin/apt-get update
    chroot "$rootfs" /usr/bin/env DEBIAN_FRONTEND=noninteractive /usr/bin/apt-get install -y \
        python3 python3-distutils python3-pyqt5 python3-serial libpython3.6 \
        binutils fonts-wqy-microhei libqt5svg5 fontconfig
    mkdir -p "$rootfs/opt/robot-build"
    touch "$rootfs/opt/robot-build/.dependencies-ready"
fi
python3 - "$project" "$rootfs/opt/robot-source" <<'PY'
from pathlib import Path
import shutil, sys
source, target = map(Path, sys.argv[1:])
for folder in ['Joy','packaging/jetson-offline']:
    origin, destination = source/folder, target/folder
    destination.mkdir(parents=True,exist_ok=True)
    for path in origin.rglob('*'):
        if '__pycache__' in path.parts or not path.is_file(): continue
        result=destination/path.relative_to(origin)
        result.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(str(path),str(result))
PY
chroot "$rootfs" /bin/bash /opt/robot-source/packaging/jetson-offline/build_in_arm64.sh
bash "$project/packaging/jetson-offline/verify_clean_environment.sh" "$project" "$rootfs/opt/robot-build/dist/TrackedInspectionRobot"
python3 "$project/packaging/jetson-offline/make_release.py" "$rootfs/opt/robot-build/dist/TrackedInspectionRobot"
echo "Native ARM64 output: $rootfs/opt/robot-build/dist/TrackedInspectionRobot"
