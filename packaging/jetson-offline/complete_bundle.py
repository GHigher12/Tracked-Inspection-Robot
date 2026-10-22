"""Collect remaining Qt/X11 dependencies and fonts for an offline ARM64 bundle."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

bundle = Path(sys.argv[1]).resolve()
glibc = {'libc.so.6','libm.so.6','libdl.so.2','libpthread.so.0','librt.so.1',
         'libresolv.so.2','libutil.so.1','libanl.so.1','ld-linux-aarch64.so.1'}
environment = dict(os.environ, LD_LIBRARY_PATH=str(bundle))
checked = set()
collected = []
while True:
    pending=[]
    for path in bundle.rglob('*'):
        if not path.is_file() or str(path) in checked: continue
        with path.open('rb') as stream:
            if stream.read(4)==b'\x7fELF': pending.append(path)
    if not pending: break
    for path in pending:
        checked.add(str(path))
        result=subprocess.run(['/usr/bin/ldd',str(path)],env=environment,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,universal_newlines=True)
        for soname, location in re.findall(r'^\s*(\S+)\s+=>\s+(/\S+)',result.stdout,re.MULTILINE):
            if soname in glibc or soname.startswith('libnss_') or (bundle/soname).exists(): continue
            if not Path(location).is_file(): raise RuntimeError('Missing library: '+location)
            shutil.copy2(location,str(bundle/soname))
            collected.append(soname)
fonts=bundle/'fonts'
fonts.mkdir(exist_ok=True)
shutil.copy2('/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',str(fonts/'wqy-microhei.ttc'))
(bundle/'fonts.conf').write_text('''<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
 <include ignore_missing="yes">/etc/fonts/fonts.conf</include>
 <dir prefix="relative">fonts</dir>
 <cachedir prefix="xdg">fontconfig</cachedir>
</fontconfig>
''',encoding='utf-8')
licenses=bundle/'licenses'
licenses.mkdir(exist_ok=True)
for name in ['fonts-wqy-microhei','python3-pyqt5','libqt5core5a','libqt5gui5','libqt5widgets5','libpython3.6']:
    source=Path('/usr/share/doc')/name/'copyright'
    if source.is_file(): shutil.copy2(str(source),str(licenses/(name+'.txt')))
shutil.copy2('/opt/robot-source/Joy/icon/robot_logo_256.png',str(bundle/'icon.png'))
report={'python':sys.version,'platform':sys.platform,'architecture':os.uname().machine,
        'pyinstaller':'4.10','system_libraries_added':collected,'network_required_at_runtime':False}
(bundle/'build-info.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('Offline dependency collection complete:',len(collected),'additional libraries',flush=True)
