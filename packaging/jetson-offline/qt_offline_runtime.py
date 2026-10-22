"""Point Qt/fontconfig at fonts inside the standalone Linux bundle."""
import os
import sys

base = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
os.environ['FONTCONFIG_FILE'] = os.path.join(base, 'fonts.conf')
os.environ['QT_QPA_FONTDIR'] = os.path.join(base, 'fonts')
os.environ.setdefault('QT_XCB_GL_INTEGRATION', 'none')
