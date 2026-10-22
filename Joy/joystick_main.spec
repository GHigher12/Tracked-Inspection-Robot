# Build with: python -m PyInstaller --noconfirm --clean Joy/joystick_main.spec
from pathlib import Path

SOURCE = Path(SPECPATH)
a = Analysis(
    [str(SOURCE / 'joystick_main.py')],
    pathex=[str(SOURCE)],
    binaries=[],
    datas=[(str(SOURCE / 'QSS'), 'QSS')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'PyQt5.QtWebEngineWidgets'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='TrackedInspectionRobot',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(SOURCE / 'icon' / 'robot_logo_256.png')],
)
