"""Human-editable startup actions. Validate everything before opening serial."""
import copy
import json
import math
import os
from pathlib import Path
import re
import shutil

MOTORS = ("rotation", "left", "right", "walk", "lift")
DEFAULT_PROFILE = {
    "enabled": True,
    "port": "/dev/ttyUSB0",
    "baudrate": 115200,
    "connection_timeout_seconds": 60,
    "settle_seconds": 2,
    "actions": [
        {"name": "正向初始化", "duration_seconds": 5,
         "motor_speeds": dict(zip(MOTORS, [0, 10, 10, 50, 50]))},
        {"name": "反向回退", "duration_seconds": 5,
         "motor_speeds": dict(zip(MOTORS, [0, -10, -10, -50, -50]))},
    ],
}


def _seconds(value, field, minimum, maximum):
    if type(value) not in (int, float) or not minimum <= value <= maximum or not math.isfinite(value):
        raise ValueError("{} 必须为 {}～{} 秒的数字".format(field, minimum, maximum))
    return value


def validate_profile(profile):
    if not isinstance(profile, dict):
        raise ValueError("启动配置必须为 JSON 对象")
    result = copy.deepcopy(DEFAULT_PROFILE)
    result.update(copy.deepcopy(profile))
    if "actions" not in profile and result["port"] == "/dev/ttyTHS1":
        result["port"] = DEFAULT_PROFILE["port"]
    if type(result["enabled"]) is not bool:
        raise ValueError("enabled 必须为 true 或 false")
    port = result["port"]
    if not isinstance(port, str) or not re.fullmatch(
            r"/dev/(?:tty(?:USB|ACM|THS|S)\d+|robot_rs485|serial/by-id/[^/\s]+)", port):
        raise ValueError("port 必须是有效的 Linux 串口路径，例如 /dev/ttyUSB0")
    if type(result["baudrate"]) is not int or result["baudrate"] not in (9600, 19200, 38400, 57600, 115200):
        raise ValueError("baudrate 必须为 9600、19200、38400、57600 或 115200")
    _seconds(result["connection_timeout_seconds"], "connection_timeout_seconds", 1, 600)
    _seconds(result["settle_seconds"], "settle_seconds", 0, 60)
    actions = result["actions"]
    if not isinstance(actions, list) or not 1 <= len(actions) <= 100:
        raise ValueError("actions 必须包含 1～100 个动作")
    total = 0
    for index, action in enumerate(actions, 1):
        if not isinstance(action, dict):
            raise ValueError("动作 {} 必须是 JSON 对象".format(index))
        name = action.get("name", "动作 {}".format(index))
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            raise ValueError("动作 {} 的 name 必须为 1～80 字符".format(index))
        action["name"] = name
        duration = _seconds(action.get("duration_seconds"), "动作 {} duration_seconds".format(index), 0.001, 600)
        total += duration
        speeds = action.get("motor_speeds")
        if not isinstance(speeds, dict) or set(speeds) != set(MOTORS):
            raise ValueError("动作 {} 的 motor_speeds 必须包含 rotation、left、right、walk、lift 五项".format(index))
        if any(type(value) is not int or not -300 <= value <= 300 for value in speeds.values()):
            raise ValueError("动作 {} 的电机速度必须为 -300～300 的整数".format(index))
    if total > 3600:
        raise ValueError("初始化动作总时间不得超过 3600 秒")
    return result


def load_profile(filename):
    path = Path(filename)
    if path.stat().st_size > 1048576:
        raise ValueError("启动配置文件不能超过 1 MB")
    return validate_profile(json.loads(path.read_text(encoding="utf-8-sig")))


def prepare_profile(filename, baudrate=None):
    """Add new defaults to old profiles without overwriting custom actions."""
    path = Path(filename)
    profile = load_profile(path) if path.exists() else copy.deepcopy(DEFAULT_PROFILE)
    if baudrate is not None:
        profile["baudrate"] = baudrate
    profile = validate_profile(profile)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(str(path), str(path) + ".before")
    temporary = path.with_name(path.name + ".tmp-" + str(os.getpid()))
    try:
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(profile, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(0o600)
        os.replace(str(temporary), str(path))
    finally:
        if temporary.exists():
            temporary.unlink()
    return profile
