"""Create network-independent tar and deb packages from the frozen application."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT=Path(__file__).resolve().parents[2]
bundle=Path(sys.argv[1]).resolve()
output=ROOT/'dist'
output.mkdir(exist_ok=True)
packaging=ROOT/'packaging/jetson-offline'
for name in ['run.sh','install.sh','README.txt','configure-login-startup.sh','login-start.sh','登录后自启动说明.md',
             'startup.example.json','启动配置说明.md']:
    shutil.copy2(str(packaging/name),str(bundle/name))
for name in ['run.sh','install.sh','configure-login-startup.sh','login-start.sh','TrackedInspectionRobot']:
    (bundle/name).chmod(0o755)

def owner(info):
    info.uid=info.gid=0
    info.uname=info.gname='root'
    return info

archive=output/'robot.tar.gz'
with tarfile.open(str(archive),'w:gz') as stream:
    stream.add(str(bundle),arcname='robot',filter=owner)
deb=output/'tracked-inspection-robot-offline_1.0.0_arm64.deb'
with tempfile.TemporaryDirectory(prefix='robot-offline-deb-') as temporary:
    stage=Path(temporary)/'package'
    app=stage/'opt/tracked-inspection-robot-offline'
    app.parent.mkdir(parents=True)
    shutil.copytree(str(bundle),str(app),symlinks=True)
    launcher=stage/'usr/bin/tracked-inspection-robot-offline'
    launcher.parent.mkdir(parents=True)
    launcher.write_text('#!/bin/sh\nexec /opt/tracked-inspection-robot-offline/run.sh "$@"\n',encoding='utf-8')
    launcher.chmod(0o755)
    desktop=stage/'usr/share/applications/tracked-inspection-robot-offline.desktop'
    desktop.parent.mkdir(parents=True)
    desktop.write_text('''[Desktop Entry]
Version=1.0
Type=Application
Name=Tracked Inspection Robot (Offline)
Name[zh_CN]=巡检机器人调试软件（离线版）
Exec=/usr/bin/tracked-inspection-robot-offline
Icon=/opt/tracked-inspection-robot-offline/icon.png
Terminal=false
Categories=Science;Development;
''',encoding='utf-8')
    control=stage/'DEBIAN'
    control.mkdir(mode=0o755)
    size=sum(p.stat().st_size for p in stage.rglob('*') if p.is_file())//1024+1
    (control/'control').write_text('''Package: tracked-inspection-robot-offline
Version: 1.0.0
Section: science
Priority: optional
Architecture: arm64
Maintainer: Local Build <local@localhost>
Installed-Size: {size}
Depends: libc6 (>= 2.27)
Description: Standalone offline inspection robot controller
 ARM64 PyInstaller application including Python, Qt, joystick support and fonts.
 No network, Python package installation or apt dependency download is required.
'''.format(size=size),encoding='utf-8')
    sums=[]
    for path in stage.rglob('*'):
        if path.is_file() and 'DEBIAN' not in path.relative_to(stage).parts:
            sums.append(hashlib.md5(path.read_bytes()).hexdigest()+'  '+path.relative_to(stage).as_posix())
    (control/'md5sums').write_text('\n'.join(sorted(sums))+'\n',encoding='utf-8')
    subprocess.run(['dpkg-deb','--root-owner-group','-Zgzip','--build',str(stage),str(deb)],check=True)
shutil.copy2(str(bundle/'offline-self-check.json'),str(output/'jetson-offline-self-check.json'))
for path in [archive,deb]:
    print(path.name,round(path.stat().st_size/1048576,2),'MiB',flush=True)
