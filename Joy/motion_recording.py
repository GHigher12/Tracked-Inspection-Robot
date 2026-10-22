"""Robot speed-command recording. This protocol has no position feedback."""

import copy
import datetime
import math
import time
import uuid


MOTOR_ORDER = ["旋转", "左臂", "右臂", "行走", "升降"]
MAX_SPEED = 300


def build_motion_command(speeds):
    if len(speeds) != 5 or any(type(v) is not int or abs(v) > MAX_SPEED for v in speeds):
        raise ValueError("需要五个电机的整数速度，范围为 -300～300")
    command = [255, 1, 0] + [0] * 4  # Reserved motor channel, then motors 1–5.
    for speed in speeds:
        magnitude = abs(speed)
        command.extend([int(speed != 0), int(speed < 0), magnitude >> 8, magnitude & 255])
    command.extend([0] * 8)
    command.append(sum(command[1:]) & 255)
    return command


def reverse_segments(segments):
    result = []
    for segment in reversed(segments):
        speeds = [-v for v in segment["motor_speeds"]]
        result.append({"duration_ms": segment["duration_ms"],
                       "motor_speeds": speeds, "command": build_motion_command(speeds)})
    return result


def make_recording_pair(segments):
    forward = {
        "schema_version": 1,
        "recording_id": uuid.uuid4().hex,
        "created_at": datetime.datetime.now().astimezone().isoformat(),
        "motor_order": MOTOR_ORDER.copy(),
        "initial_state": "stopped",
        "motion_basis": "speed_and_duration_without_position_feedback",
        "kind": "forward",
        "segments": copy.deepcopy(segments),
    }
    backward = copy.deepcopy(forward)
    backward["kind"] = "return"
    backward["segments"] = reverse_segments(segments)
    return forward, backward


def validate_recording(data, kind):
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("不支持的录制文件格式")
    if (data.get("kind") != kind or data.get("motor_order") != MOTOR_ORDER
            or data.get("initial_state") != "stopped"
            or data.get("motion_basis") != "speed_and_duration_without_position_feedback"
            or not isinstance(data.get("recording_id"), str) or not data["recording_id"]):
        raise ValueError("录制类型、电机顺序或起始状态不匹配")
    segments = data.get("segments")
    if not isinstance(segments, list) or not 1 <= len(segments) <= 100000:
        raise ValueError("录制动作数量无效")
    total = 0
    for segment in segments:
        if not isinstance(segment, dict):
            raise ValueError("无效的动作段")
        duration = segment.get("duration_ms")
        if type(duration) not in (float, int) or not math.isfinite(duration) or duration < 0:
            raise ValueError("动作时长无效")
        speeds = segment.get("motor_speeds")
        if not isinstance(speeds, list):
            raise ValueError("电机速度无效")
        command = segment.get("command")
        if (not isinstance(command, list) or any(type(v) is not int for v in command)
                or command != build_motion_command(speeds)):
            raise ValueError("运动指令与电机速度、方向或校验和不一致")
        total += duration
    if total > 86400000:
        raise ValueError("单次录制不能超过 24 小时")
    return data


def validate_recording_pair(forward, backward):
    validate_recording(forward, "forward")
    validate_recording(backward, "return")
    if (forward["recording_id"] != backward["recording_id"]
            or backward["segments"] != reverse_segments(forward["segments"])):
        raise ValueError("正向与回退文件不是同一组动作，或回退方向/顺序不匹配")


class MotionRecorder:
    """Capture only successfully transmitted commands, using a monotonic clock."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.active = False
        self.segments = []

    def start(self):
        self.segments = []
        self.active = True
        self.started_at = self.changed_at = self.clock()
        self.speeds = [0] * 5

    def capture(self, speeds):
        if not self.active or list(speeds) == self.speeds:
            return
        now = self.clock()
        self._append(now)
        self.speeds = list(speeds)
        self.changed_at = now

    def _append(self, now):
        duration = round(max(0, now - self.changed_at) * 1000, 3)
        if duration > 0:
            self.segments.append({"duration_ms": duration, "motor_speeds": self.speeds.copy(),
                                  "command": build_motion_command(self.speeds)})

    def finish(self):
        if not self.active:
            raise ValueError("当前没有正在进行的录制")
        self._append(self.clock())
        self.active = False
        return copy.deepcopy(self.segments)
