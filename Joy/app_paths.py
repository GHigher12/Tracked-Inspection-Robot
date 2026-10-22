"""Writable user data locations, independent of the installation directory."""

import os
from pathlib import Path
import sys

APP_VERSION = "1.0.0"


def application_data_directory():
    override = os.environ.get("TRACKED_ROBOT_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "TrackedInspectionRobot"
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "tracked-inspection-robot"


def recordings_directory():
    return application_data_directory() / "recordings"
