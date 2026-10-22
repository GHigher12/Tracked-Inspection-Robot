"""Recording controls shared by the joystick window's send/stop paths."""

import datetime
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import time

import pygame
import serial
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (QGroupBox, QFileDialog, QGridLayout, QLabel,
                             QMessageBox, QPushButton, QVBoxLayout, QWidget)

from motion_recording import (MotionRecorder, build_motion_command,
                              make_recording_pair, validate_recording_pair)
from responsive_layout import install_responsive_layout, install_fitted_view
from app_paths import recordings_directory


class MotionRecordingMixin:
    def init_recording_controls(self):
        self.setWindowTitle(self.windowTitle() + " · 动作录制")
        install_responsive_layout(self)
        self.recorder = MotionRecorder()
        self.forward_recording = self.return_recording = None
        self.recording_unsaved = False
        self.playback_active = False
        self.last_sent_speeds = [0] * 5
        self.playback_timer = QTimer(self)
        self.playback_timer.setTimerType(Qt.PreciseTimer)
        self.playback_timer.setInterval(5)
        self.playback_timer.timeout.connect(self._playback_tick)

        dock = QGroupBox("动作录制与回放", self)
        dock.setObjectName("motionRecordingDock")
        panel = QWidget(dock)
        layout = QVBoxLayout(panel)
        row = QGridLayout()
        buttons = [
            ("button_record_start", "开始录制", self.start_recording),
            ("button_record_end", "结束录制", self.finish_recording),
            ("button_record_save", "保存录制", self.save_recording),
            ("button_record_load", "加载录制", self.load_recording),
            ("button_record_play", "播放", lambda: self.start_playback(False)),
            ("button_record_return", "回退", lambda: self.start_playback(True)),
        ]
        for index, (name, text, callback) in enumerate(buttons):
            button = QPushButton(text, panel)
            button.setObjectName(name)
            button.setFocusPolicy(Qt.NoFocus)
            button.setAutoDefault(False)
            button.setDefault(False)
            button.setMinimumHeight(32)
            button.clicked.connect(callback)
            setattr(self, name, button)
            row.addWidget(button, index // 3, index % 3)
        self.button_motion_stop = QPushButton("停止全部运动 / 取消初始化（T）", panel)
        self.button_motion_stop.setFocusPolicy(Qt.NoFocus)
        self.button_motion_stop.setMinimumHeight(32)
        self.button_motion_stop.clicked.connect(self.stop_cmd)
        row.addWidget(self.button_motion_stop, 2, 0, 1, 3)
        layout.addLayout(row)
        self.record_status = QLabel("尚未录制", panel)
        self.record_status.setWordWrap(True)
        self.record_status.setMaximumHeight(36)
        layout.addWidget(self.record_status)
        hint = QLabel("录制保存速度与时间；回退倒序反向，无位置反馈。停止按钮、T 键或手柄停止键可中止。", panel)
        hint.setStyleSheet("font-size: 12px;")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        dock_layout = QVBoxLayout(dock)
        dock_layout.setContentsMargins(4, 4, 4, 4)
        dock_layout.addWidget(panel)
        install_fitted_view(self, dock)
        self.record_status_timer = QTimer(self)
        self.record_status_timer.setInterval(100)
        self.record_status_timer.timeout.connect(self._update_record_progress)
        self.record_status_timer.start()
        self._update_recording_controls()

    def _motion_log(self, message):
        self.get_current_time()
        self.plainTextEdit.appendPlainText(message)
        if sys.stdout is not None:
            encoding = sys.stdout.encoding or "utf-8"
            print(message.encode(encoding, errors="replace").decode(encoding))

    def _connected(self):
        return not self.ser_flag and self.ser.is_open

    def _require_connection(self):
        if self._connected():
            return True
        QMessageBox.warning(self, "串口未打开", "请先选择并打开机器人串口。")
        return False

    def _send_speeds(self, speeds, from_playback=False):
        """Single write path: record after a complete successful serial write."""
        if self.playback_active and not from_playback:
            return False
        packet = build_motion_command(list(speeds))
        try:
            if not self._connected():
                raise serial.SerialException("串口未打开或已断开")
            count = self.ser.write(bytes(packet))
            if count != len(packet):
                raise serial.SerialTimeoutException("运动指令未完整写入串口")
        except (serial.SerialException, OSError) as exc:
            # A partial write can leave a motor running: try STOP once before closing.
            try:
                if self.ser.is_open:
                    self.ser.write(bytes(build_motion_command([0] * 5)))
            except (serial.SerialException, OSError):
                pass
            was_playing = self.playback_active
            self.playback_timer.stop()
            self.playback_active = False
            self._startup_finished(False)
            if was_playing:
                self.comboBox_speed_threshold.setCurrentIndex(self.playback_previous_threshold)
            self.recorder.active = False
            self.ser_flag = True
            try:
                self.ser.close()
            except (serial.SerialException, OSError):
                pass
            self.pushButton_open.setText("打开串口")
            self.record_status.setText("通信失败：本次操作已中止；无法确认机器人实际位置。")
            self._update_recording_controls()
            self._motion_log(f"串口发送失败：{exc}；已尝试发送停止指令，请检查设备。")
            return False
        self.last_sent_speeds = list(speeds)
        self.recorder.capture(speeds)
        self.cmd = packet
        return True

    def _show_motor_speeds(self, speeds):
        self.motion_speed = list(speeds)
        self.motion_list = self.handle_motion_list(self.motion_speed)
        for index, speed in enumerate(speeds):
            self.spinBox_list[index].setValue(speed)
            self.lcdNumber_list[index].display(speed)

    def _update_recording_controls(self):
        recording, playing = self.recorder.active, self.playback_active
        ready = self.forward_recording is not None
        self.button_record_start.setEnabled(not recording and not playing)
        self.button_record_end.setEnabled(recording)
        self.button_record_save.setEnabled(ready and not recording and not playing)
        self.button_record_load.setEnabled(not recording and not playing)
        movable = ready and any(any(s["motor_speeds"]) for s in self.forward_recording["segments"])
        self.button_record_play.setEnabled(bool(movable) and not recording and not playing)
        self.button_record_return.setEnabled(bool(movable) and not recording and not playing)
        self.pushButton_open.setEnabled(not recording and not playing)
        self.pushButton_check.setEnabled(not recording and not playing)
        for widget in (self.comboBox_serial, self.comboBox_baud, self.comboBox_databit,
                       self.comboBox_checkbit, self.comboBox_stopbit, self.pushButton_about):
            widget.setEnabled(not playing)
        self.radioButton.setEnabled(not playing)
        self.comboBox_speed_threshold.setEnabled(not playing)
        self.pushButton_send.setEnabled(not playing and not self.joystick_flag)
        for widget in self.spinBox_list + self.slider_list:
            widget.setEnabled(not playing)

    def _update_record_progress(self):
        if self.recorder.active:
            elapsed = self.recorder.clock() - self.recorder.started_at
            self.record_status.setText(f"● 正在录制　{elapsed:.1f} 秒　已记录 {len(self.recorder.segments)} 个动作段")
            if elapsed >= 86400:
                self.finish_recording()
        elif getattr(self, "startup_active", False):
            if not self.startup_waiting:
                segment = self.playback_segments[self.playback_index]
                self.record_status.setText("初始化 {}/{}：{}，持续 {:g} 秒；已运行 {:.1f} 秒。T / 停止可中止。".format(
                    self.playback_index + 1, len(self.playback_segments), segment["name"],
                    segment["duration_ms"] / 1000, time.monotonic() - self.playback_started_at))
        elif self.playback_active:
            action = "回退" if self.playback_return else "播放"
            self.record_status.setText(f"正在{action}　动作段 {self.playback_index + 1}/{len(self.playback_segments)}"
                                       f"　已运行 {time.monotonic() - self.playback_started_at:.1f} 秒")

    def _confirm_replace_recording(self):
        if not self.recording_unsaved:
            return True
        with self.pause_gamepad_for_dialog():
            answer = QMessageBox.question(self, "未保存的录制", "当前录制尚未保存，是否先保存？",
                                          QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
                                          QMessageBox.Save)
        if answer == QMessageBox.Save:
            return self.save_recording()
        return answer == QMessageBox.Discard

    @contextmanager
    def pause_gamepad_for_dialog(self):
        was_active = self.joystick_timer.isActive()
        self.joystick_timer.stop()
        try:
            yield
        finally:
            if pygame.display.get_init():
                pygame.event.clear()
            if was_active and self.joystick_flag:
                self.joystick_timer.start(10)

    def start_recording(self):
        if self.recorder.active or self.playback_active or not self._require_connection():
            return
        if not self._send_speeds([0] * 5):
            return
        self._show_motor_speeds([0] * 5)
        if not self._confirm_replace_recording():
            return
        self.forward_recording = self.return_recording = None
        self.recording_unsaved = False
        self.recorder.start()
        self._update_recording_controls()
        self._update_record_progress()
        self._motion_log("开始录制：已发送停止指令，以本次录制起始状态作为相对起点。")

    def finish_recording(self):
        if not self.recorder.active:
            return
        # Capture the last held motor command up to the successfully sent STOP.
        if not self._send_speeds([0] * 5):
            return
        segments = self.recorder.finish()
        self._show_motor_speeds([0] * 5)
        if not segments:
            self.record_status.setText("录制时间过短，未生成动作。")
            self._update_recording_controls()
            return
        self.forward_recording, self.return_recording = make_recording_pair(segments)
        self.recording_unsaved = True
        duration = sum(s["duration_ms"] for s in segments) / 1000
        self.record_status.setText(f"✓ 录制完成：{len(segments)} 个动作段，{duration:.3f} 秒；"
                                   "正向与回退动作已生成，尚未保存。")
        self._motion_log(self.record_status.text())
        self._update_recording_controls()

    def save_recording(self):
        if self.recorder.active or self.playback_active or self.forward_recording is None:
            return False
        root = recordings_directory()
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, "保存失败", str(exc))
            return False
        with self.pause_gamepad_for_dialog():
            parent = QFileDialog.getExistingDirectory(self, "选择保存目录（将新建本次录制文件夹）", str(root))
        if not parent:
            return False
        target = Path(parent) / (datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                                 + "_" + self.forward_recording["recording_id"][:8])
        try:
            validate_recording_pair(self.forward_recording, self.return_recording)
            target.mkdir()
            for name, data in (("forward.json", self.forward_recording), ("return.json", self.return_recording)):
                (target / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "保存失败", f"未能保存完整的两个文件，请重新保存。\n{exc}")
            return False
        self.recording_unsaved = False
        self.record_status.setText(f"✓ 已保存：{target}（forward.json 和 return.json）")
        self._motion_log(self.record_status.text())
        return True

    def load_recording(self):
        if self.recorder.active or self.playback_active or not self._confirm_replace_recording():
            return
        root = recordings_directory()
        with self.pause_gamepad_for_dialog():
            selected, _ = QFileDialog.getOpenFileName(self, "选择正向或回退文件（自动读取同组两个文件）",
                                                     str(root), "录制文件 (forward.json return.json)")
        if not selected:
            return
        try:
            folder = Path(selected).parent
            if any((folder / name).stat().st_size > 50000000 for name in ("forward.json", "return.json")):
                raise ValueError("录制文件过大")
            forward = json.loads((folder / "forward.json").read_text(encoding="utf-8"))
            backward = json.loads((folder / "return.json").read_text(encoding="utf-8"))
            validate_recording_pair(forward, backward)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "加载失败", str(exc))
            return
        self.forward_recording, self.return_recording = forward, backward
        self.recording_unsaved = False
        self.record_status.setText(f"✓ 已加载 {len(forward['segments'])} 个动作段：{folder}")
        self._update_recording_controls()

    def start_playback(self, backward=False):
        if self.recorder.active or self.playback_active or self.forward_recording is None:
            return
        if not self._require_connection():
            return
        if not self._send_speeds([0] * 5):
            return
        self._show_motor_speeds([0] * 5)
        self.playback_return = backward
        self.playback_segments = (self.return_recording if backward else self.forward_recording)["segments"]
        self.playback_previous_threshold = self.comboBox_speed_threshold.currentIndex()
        peak = max(abs(v) for segment in self.playback_segments for v in segment["motor_speeds"])
        if peak > self.max_speed:
            threshold_index = next(i for i, value in enumerate(self.speed_threshold) if int(value) >= peak)
            self.comboBox_speed_threshold.setCurrentIndex(threshold_index)
        self.playback_index = -1
        self.playback_active = True
        self.playback_started_at = time.monotonic()
        self._update_recording_controls()
        self._motion_log("开始回退：按录制的相反顺序、相反方向执行。" if backward else "开始播放录制动作。")
        self._advance_playback()
        if self.playback_active:
            self.playback_timer.start()

    def _advance_playback(self):
        self.playback_index += 1
        if self.playback_index >= len(self.playback_segments):
            self.stop_playback(completed=True)
            return
        segment = self.playback_segments[self.playback_index]
        if not self._send_speeds(segment["motor_speeds"], from_playback=True):
            return
        self._show_motor_speeds(segment["motor_speeds"])
        if getattr(self, "startup_active", False):
            self._motion_log("初始化动作 {}/{}：{}，速度 {}，持续 {:g} 秒。".format(
                self.playback_index + 1, len(self.playback_segments), segment["name"],
                segment["motor_speeds"], segment["duration_ms"] / 1000))
        self.playback_deadline = time.monotonic() + segment["duration_ms"] / 1000

    def _playback_tick(self):
        if getattr(self, "startup_waiting", False):
            return
        if self.playback_active and time.monotonic() >= self.playback_deadline:
            self._advance_playback()

    def stop_playback(self, completed=False):
        if not self.playback_active:
            return
        if getattr(self, "startup_waiting", False):
            self.cancel_startup_wait()
            return
        self.playback_timer.stop()
        if not self._send_speeds([0] * 5, from_playback=True):
            return
        self.playback_active = False
        self._show_motor_speeds([0] * 5)
        self.comboBox_speed_threshold.setCurrentIndex(self.playback_previous_threshold)
        if pygame.display.get_init():
            pygame.event.clear()
        action = "回退" if self.playback_return else "播放"
        is_startup = getattr(self, "startup_active", False)
        if is_startup:
            action = "初始化"
            self._startup_finished(completed)
        message = f"{action}指令执行完成，已发送停止指令。" if completed else f"{action}已中止，已发送停止指令；尚未完成全部动作。"
        if completed and self.playback_return:
            message += "实际位置请以机器人反馈或现场确认为准。"
        self.record_status.setText(message)
        self._motion_log(message)
        self._update_recording_controls()

    def shutdown_motion(self):
        if self.playback_active:
            self.stop_playback()
        elif self.recorder.active:
            self.finish_recording()
        elif self._connected():
            self._send_speeds([0] * 5)
            self._show_motor_speeds([0] * 5)
