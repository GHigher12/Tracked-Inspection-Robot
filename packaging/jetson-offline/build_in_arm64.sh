#!/usr/bin/env bash
# Run inside an Ubuntu 18.04 ARM64 environment. Building needs network; using the result does not.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
export LC_ALL=C.UTF-8
export PIP_DISABLE_PIP_VERSION_CHECK=1
export SDL_VIDEODRIVER=dummy
mkdir -p /opt/robot-build/bootstrap /opt/robot-build/work /opt/robot-build/dist
/usr/bin/python3 - <<'PY'
from pathlib import Path
import zipfile
wheel = next(Path('/wheelhouse').glob('pip-21.3.1-*.whl'))
with zipfile.ZipFile(str(wheel)) as archive:
    archive.extractall('/opt/robot-build/bootstrap')
PY
export PYTHONPATH=/opt/robot-build/bootstrap
/usr/bin/python3 -m pip install --no-index --find-links=/wheelhouse \
    pip==21.3.1 setuptools==59.6.0 wheel==0.37.1 altgraph==0.17.3 \
    importlib-metadata==4.8.3 zipp==3.6.0 typing-extensions==4.1.1 \
    pyinstaller-hooks-contrib==2021.5 packaging==21.3 pyparsing==3.0.9 \
    pyinstaller==4.10 pygame==2.1.2
unset PYTHONPATH
cd /opt/robot-source
/usr/bin/python3 -m PyInstaller --clean --noconfirm \
    --workpath /opt/robot-build/work --distpath /opt/robot-build/dist \
    packaging/jetson-offline/robot_linux.spec
/usr/bin/python3 packaging/jetson-offline/complete_bundle.py /opt/robot-build/dist/TrackedInspectionRobot
cd /tmp
/opt/robot-build/dist/TrackedInspectionRobot/TrackedInspectionRobot --self-check /opt/robot-build/arm64-self-check.json
echo 'ARM64 PyInstaller build and resource self-check complete.'
