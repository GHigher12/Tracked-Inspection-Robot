"""Enumerate physical ports and Windows virtual ports absent from SetupAPI."""

import glob
import os
import re
import stat
import sys

from serial.tools import list_ports
from serial.tools.list_ports_common import ListPortInfo

DEFAULT_LINUX_PORT = "/dev/ttyUSB0"


def _port_key(device):
    return device.upper() if sys.platform == "win32" else os.path.realpath(device)


def _linux_device_ports():
    """Some Jetson/older pyserial installations omit existing device nodes."""
    for pattern in ("/dev/ttyUSB*", "/dev/ttyACM*", "/dev/ttyTHS*", "/dev/ttyS*",
                    "/dev/serial/by-id/*"):
        for device in sorted(glob.glob(pattern)):
            try:
                if not stat.S_ISCHR(os.stat(device).st_mode):
                    continue
            except OSError:
                continue
            info = ListPortInfo(device)
            info.description = "Linux 串口设备（设备节点扫描）"
            yield info


def _windows_registry_ports():
    import winreg

    ports = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
            for index in range(winreg.QueryInfoKey(key)[1]):
                source, device, _ = winreg.EnumValue(key, index)
                if not isinstance(device, str) or not re.fullmatch(r"COM\d+", device, re.IGNORECASE):
                    continue
                info = ListPortInfo(device.upper())
                info.description = "虚拟串口（Windows 映射）" if "vserial" in source.lower() else "系统串口（Windows 映射）"
                info.hwid = source
                ports.append(info)
    except OSError:
        pass
    return ports


def discover_serial_ports():
    try:
        ports = {_port_key(port.device): port for port in list_ports.comports()}
    except OSError:
        ports = {}
    if sys.platform == "win32":
        for port in _windows_registry_ports():
            ports.setdefault(port.device.upper(), port)
    elif sys.platform.startswith("linux"):
        for port in _linux_device_ports():
            ports.setdefault(_port_key(port.device), port)
    return sorted(ports.values())
