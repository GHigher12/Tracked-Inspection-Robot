from pathlib import Path

SOURCE = Path('/opt/robot-source/Joy')
PACKAGING = Path('/opt/robot-source/packaging/jetson-offline')
a = Analysis(
    [str(SOURCE / 'joystick_main.py')],
    pathex=[str(SOURCE)],
    binaries=[],
    datas=[(str(SOURCE / 'QSS'), 'QSS')],
    hiddenimports=['serial.tools.list_ports_linux'],
    hookspath=[],
    runtime_hooks=[str(PACKAGING / 'qt_offline_runtime.py')],
    excludes=['tkinter', 'PyQt5.QtWebEngineWidgets', 'numpy', 'matplotlib'],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='TrackedInspectionRobot',
          debug=False, bootloader_ignore_signals=False, strip=False, upx=False, console=True)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas,
               strip=False, upx=False, name='TrackedInspectionRobot')
