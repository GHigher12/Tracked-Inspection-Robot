#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [[ "$(uname -m)" != "aarch64" ]]; then
    echo "This installer requires ARM64/aarch64 (NVIDIA Jetson)."
    exit 1
fi
if [[ ! -r /etc/os-release ]]; then
    echo "Ubuntu 18.04 with a graphical desktop is required."
    exit 1
fi
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "18.04" ]]; then
    echo "This package requires Ubuntu 18.04 and its system Python 3.6."
    exit 1
fi
packages=(tracked-inspection-robot_*_arm64.deb)
if [[ ${#packages[@]} -ne 1 || ! -f "${packages[0]}" ]]; then
    echo "Keep exactly one tracked-inspection-robot ARM64 .deb beside install.sh."
    exit 1
fi
if [[ $EUID -eq 0 ]]; then
    elevate=()
    target_user="${SUDO_USER:-}"
else
    elevate=(sudo)
    target_user="$(id -un)"
fi
"${elevate[@]}" apt-get update
"${elevate[@]}" apt-get install -y "./${packages[0]}"
if [[ -n "$target_user" && "$target_user" != "root" ]]; then
    "${elevate[@]}" usermod -a -G dialout "$target_user"
    echo "Serial permissions added for $target_user. Log out and back in once."
fi
echo "Installed. Launch 'Tracked Inspection Robot' from Applications, or run:"
echo "  tracked-inspection-robot"
