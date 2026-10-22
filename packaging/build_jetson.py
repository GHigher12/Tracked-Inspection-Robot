"""Build an ARM64 Debian installer using Ubuntu's native Python/Qt packages.

Windows hosts invoke dpkg-deb in WSL; no ARM binaries are cross-compiled.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Joy"))
from app_paths import APP_VERSION

APP_FILES = ["joystick_main.py", "IIR_Test.py", "author_dialog.py", "robot_resources.py",
             "recording_controls.py", "motion_recording.py", "responsive_layout.py",
             "serial_ports.py", "app_paths.py", "startup_control.py", "startup_profile.py"]


def vendor_wheel():
    lock = json.loads((ROOT / "packaging/jetson/vendor-lock.json").read_text(encoding="utf-8"))
    cache = ROOT / "build/vendor"
    cache.mkdir(parents=True, exist_ok=True)
    wheel = cache / lock["filename"]
    if not wheel.is_file() or hashlib.sha256(wheel.read_bytes()).hexdigest() != lock["sha256"]:
        print("Downloading pinned ARM64 pygame runtime...", flush=True)
        partial = wheel.with_suffix(".part")
        with urllib.request.urlopen(lock["url"], timeout=45) as response, partial.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if hashlib.sha256(partial.read_bytes()).hexdigest() != lock["sha256"]:
            raise ValueError("ARM64 pygame wheel SHA256 does not match vendor-lock.json")
        partial.replace(wheel)
    return wheel


def wsl_path(path):
    path = path.resolve()
    if not path.drive or len(path.drive) != 2:
        raise ValueError("WSL 构建需要本地盘符路径")
    return "/mnt/" + path.drive[0].lower() + "/" + "/".join(path.parts[1:])


def build(output):
    wheel = vendor_wheel()
    output.mkdir(parents=True, exist_ok=True)
    filename = "tracked-inspection-robot_" + APP_VERSION + "_arm64.deb"
    deb = output / filename
    with tempfile.TemporaryDirectory(prefix="tracked-robot-deb-") as temporary:
        stage = Path(temporary) / "package"
        app = stage / "opt/tracked-inspection-robot/Joy"
        app.mkdir(parents=True)
        for name in APP_FILES:
            shutil.copyfile(str(ROOT / "Joy" / name), str(app / name))
        shutil.copytree(str(ROOT / "Joy/QSS"), str(app / "QSS"))
        vendor = stage / "opt/tracked-inspection-robot/vendor"
        vendor.mkdir()
        with zipfile.ZipFile(str(wheel)) as archive:
            for member in archive.namelist():
                if Path(member).is_absolute() or ".." in Path(member).parts:
                    raise ValueError("Unsafe wheel member")
            archive.extractall(str(vendor))
        copies = [
            (ROOT / "packaging/jetson/launch.py", "opt/tracked-inspection-robot/launch.py"),
            (ROOT / "packaging/jetson/vendor-lock.json", "usr/share/doc/tracked-inspection-robot/vendor-lock.json"),
            (ROOT / "packaging/jetson/launcher.sh", "usr/bin/tracked-inspection-robot"),
            (ROOT / "packaging/jetson/tracked-inspection-robot.desktop", "usr/share/applications/tracked-inspection-robot.desktop"),
            (ROOT / "Joy/icon/robot_logo_256.png", "usr/share/icons/hicolor/256x256/apps/tracked-inspection-robot.png"),
            (ROOT / "packaging/jetson/README.txt", "usr/share/doc/tracked-inspection-robot/README.txt"),
        ]
        for source, relative in copies:
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(source), str(target))
        for path in stage.rglob("*"):
            path.chmod(0o755 if path.is_dir() else 0o644)
        (stage / "usr/bin/tracked-inspection-robot").chmod(0o755)
        control_dir = stage / "DEBIAN"
        control_dir.mkdir(mode=0o755)
        size = sum(path.stat().st_size for path in stage.rglob("*") if path.is_file()) // 1024 + 1
        control = (ROOT / "packaging/jetson/control").read_text(encoding="utf-8")
        (control_dir / "control").write_text(control.replace("@VERSION@", APP_VERSION).replace("@SIZE@", str(size)), encoding="utf-8")
        entries = []
        for path in sorted(stage.rglob("*")):
            if path.is_file() and "DEBIAN" not in path.relative_to(stage).parts:
                entries.append(hashlib.md5(path.read_bytes()).hexdigest() + "  " + path.relative_to(stage).as_posix())
        (control_dir / "md5sums").write_text("\n".join(entries) + "\n", encoding="utf-8")
        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zgzip", "--build", str(stage), str(deb)], check=True)
    bundle = output / ("TrackedInspectionRobot-Jetson-Ubuntu18.04-arm64-" + APP_VERSION + ".tar.gz")
    with tarfile.open(str(bundle), "w:gz") as archive:
        for source, name, mode in [(deb, filename, 0o644),
                                   (ROOT / "packaging/jetson/install.sh", "install.sh", 0o755),
                                   (ROOT / "packaging/jetson/README.txt", "README.txt", 0o644)]:
            info = archive.gettarinfo(str(source), arcname=name)
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            info.mode = mode
            with source.open("rb") as stream:
                archive.addfile(info, stream)
    subprocess.run(["dpkg-deb", "--info", str(deb)], check=True)
    print("DEB:", deb)
    print("BUNDLE:", bundle)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    parser.add_argument("--wsl-distro", default="Ubuntu")
    args = parser.parse_args()
    if os.name == "nt":
        vendor_wheel()
        subprocess.run(["wsl.exe", "-d", args.wsl_distro, "--", "python3", wsl_path(Path(__file__)),
                        "--output-dir", wsl_path(args.output_dir)], check=True)
    else:
        build(args.output_dir.resolve())
