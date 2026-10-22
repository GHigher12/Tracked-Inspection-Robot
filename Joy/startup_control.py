"""Explicit desktop-login startup profile; never enabled by a normal launch."""
import json
import os
from pathlib import Path
import time

import serial
from PyQt5.QtCore import QTimer
from app_paths import application_data_directory
from startup_profile import load_profile, MOTORS


class StartupControlMixin:
    def start_login_initialization(self, filename):
        self.startup_active = False
        self.startup_waiting = False
        self.startup_marker = None
        try:
            profile = load_profile(filename)
            port, baudrate = profile["port"], profile["baudrate"]
            if not profile["enabled"]:
                self.record_status.setText("登录自启动初始化已禁用。")
                return
            boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            state_dir = application_data_directory() / "startup"
            state_dir.mkdir(parents=True, exist_ok=True)
            self.startup_marker_path = state_dir / (boot_id + ".json")
        except (OSError, ValueError) as exc:
            self._motion_log("自启动配置错误，未连接或运动：{}".format(exc))
            self.record_status.setText("自启动配置错误，请查看日志。")
            return
        self.startup_active = self.startup_waiting = True
        self.playback_active = True  # Same input interlock and STOP keys as replay.
        self.playback_previous_threshold = self.comboBox_speed_threshold.currentIndex()
        self.playback_return = False
        self.playback_segments = [
            {"name": action["name"],
             "motor_speeds": [action["motor_speeds"][motor] for motor in MOTORS],
             "duration_ms": round(action["duration_seconds"] * 1000)}
            for action in profile["actions"]]
        self.playback_index = -1
        self.startup_baudrate = baudrate
        self.startup_port = port
        self.startup_connection_timeout = profile["connection_timeout_seconds"]
        self.startup_settle_seconds = profile["settle_seconds"]
        self.startup_timeout = time.monotonic() + self.startup_connection_timeout
        self.startup_ready_at = None
        self.startup_last_error = "等待设备"
        self.startup_timer = QTimer(self)
        self.startup_timer.setInterval(250)
        self.startup_timer.timeout.connect(self._startup_tick)
        self._update_recording_controls()
        self._motion_log("桌面登录后启动：等待 {}，{}，8N1；可按 T 或停止按钮取消。".format(port, baudrate))
        self._motion_log("启动配置：{}；{} 个动作，总时间 {:g} 秒。".format(
            Path(filename).resolve(), len(self.playback_segments),
            sum(segment["duration_ms"] for segment in self.playback_segments) / 1000))
        self.startup_timer.start()
        self._startup_tick()

    def _startup_tick(self):
        if not self.startup_active:
            self.startup_timer.stop()
            return
        if not self._connected() and time.monotonic() >= self.startup_timeout:
            self.cancel_startup_wait("串口连接超时：" + self.startup_last_error)
            return
        if not self._connected():
            try:
                self.ser.port = self.startup_port
                self.ser.baudrate = self.startup_baudrate
                self.ser.bytesize = serial.EIGHTBITS
                self.ser.parity = serial.PARITY_NONE
                self.ser.stopbits = serial.STOPBITS_ONE
                self.ser.timeout = 0
                self.ser.write_timeout = 0.5
                self.ser.exclusive = True
                self.ser.open()
            except (OSError, serial.SerialException) as exc:
                self.startup_last_error = str(exc)
                self.record_status.setText("等待 {}（最多 {:g} 秒）：{}".format(
                    self.startup_port, self.startup_connection_timeout, exc))
                return
            self.ser_flag = False
            if self.comboBox_serial.findText(self.ser.port) < 0:
                self.comboBox_serial.addItem(self.ser.port)
            self.Com_Dict[self.ser.port] = "Jetson RS485"
            self.comboBox_serial.setCurrentText(self.ser.port)
            self.comboBox_baud.setCurrentText(str(self.startup_baudrate))
            self.comboBox_databit.setCurrentText("8")
            self.comboBox_checkbit.setCurrentText("None")
            self.comboBox_stopbit.setCurrentText("1")
            self.pushButton_open.setText("关闭串口")
            if not self._send_speeds([0] * 5, from_playback=True):
                return
            self.startup_ready_at = time.monotonic() + self.startup_settle_seconds
            self.record_status.setText("串口已连接，等待控制器就绪（{:g} 秒）；T / 停止可取消。".format(self.startup_settle_seconds))
        if time.monotonic() < self.startup_ready_at:
            return
        self.startup_timer.stop()
        try:
            # Exclusive creation persists through crashes and logout/login: once per boot.
            descriptor = os.open(str(self.startup_marker_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            self.startup_marker = self.startup_marker_path
            with os.fdopen(descriptor, "w") as stream:
                json.dump({"state": "started", "port": self.ser.port}, stream)
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError:
            self.cancel_startup_wait("本次开机已执行或尝试过初始化，跳过重复运动；串口已连接。")
            return
        except OSError as exc:
            self.cancel_startup_wait("无法保存初始化状态，已取消运动：" + str(exc))
            return
        self.startup_waiting = False
        peak = max(abs(value) for segment in self.playback_segments for value in segment["motor_speeds"])
        if peak > self.max_speed:
            threshold = next(i for i, value in enumerate(self.speed_threshold) if int(value) >= peak)
            self.comboBox_speed_threshold.setCurrentIndex(threshold)
        self.playback_started_at = time.monotonic()
        self._motion_log("初始化开始：按启动配置中的动作顺序执行，完成后停止全部电机。")
        self._advance_playback()
        if self.playback_active:
            self.playback_timer.start()

    def cancel_startup_wait(self, message="登录初始化已取消，未开始运动。"):
        self.startup_timer.stop()
        if self._connected():
            if not self._send_speeds([0] * 5, from_playback=True):
                return
        self.playback_active = False
        self._startup_finished(False)
        self.record_status.setText(message)
        self._motion_log(message)
        self._update_recording_controls()

    def _startup_finished(self, completed):
        if not getattr(self, "startup_active", False):
            return
        self.startup_timer.stop()
        self.startup_active = self.startup_waiting = False
        if self.startup_marker:
            try:
                self.startup_marker.write_text(json.dumps({
                    "state": "completed" if completed else "aborted",
                    "port": self.startup_port, "time": time.time(),
                }), encoding="utf-8")
            except OSError as exc:
                self._motion_log("初始化状态写入失败：" + str(exc))
