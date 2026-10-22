"""Use the private ARM64 pygame wheel and Ubuntu's system Qt/serial packages."""
from pathlib import Path
import runpy
import sys

root = Path(__file__).resolve().parent
sys.path[:0] = [str(root / "Joy"), str(root / "vendor")]
sys.argv[0] = str(root / "Joy/joystick_main.py")
runpy.run_path(sys.argv[0], run_name="__main__")
