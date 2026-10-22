import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Joy"))

import serial
from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from motion_recording import (MotionRecorder, build_motion_command,
                              make_recording_pair, reverse_segments,
                              validate_recording_pair)
from joystick_main import MyMainWindow
from serial.tools.list_ports_common import ListPortInfo
from serial_ports import discover_serial_ports
from app_paths import application_data_directory, recordings_directory


class RecordingTests(unittest.TestCase):
    def test_recordings_use_user_data_directory_or_explicit_override(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(os.environ, {"TRACKED_ROBOT_DATA_DIR": temporary}):
                self.assertEqual(recordings_directory(), Path(temporary).resolve() / "recordings")
            with patch.dict(os.environ, {"XDG_DATA_HOME": temporary}, clear=True), \
                    patch("app_paths.sys.platform", "linux"):
                self.assertEqual(application_data_directory(), Path(temporary) / "tracked-inspection-robot")

    def test_windows_virtual_port_fallback_and_deduplication(self):
        physical = ListPortInfo("COM3")
        physical.description = "USB adapter"
        fallback = [ListPortInfo("COM1"), ListPortInfo("COM2"), ListPortInfo("COM3")]
        with patch("serial_ports.list_ports.comports", return_value=[physical]), \
                patch("serial_ports._windows_registry_ports", return_value=fallback), \
                patch("serial_ports.sys.platform", "win32"):
            ports = discover_serial_ports()
        self.assertEqual([port.device for port in ports], ["COM1", "COM2", "COM3"])
        self.assertEqual(ports[-1].description, "USB adapter")

    def test_protocol_motor_order_high_byte_and_checksum(self):
        packet = build_motion_command([10, -20, 300, -300, 0])
        self.assertEqual(len(packet), 36)
        self.assertEqual(packet[:7], [255, 1, 0, 0, 0, 0, 0])
        self.assertEqual(packet[7:27], [1, 0, 0, 10, 1, 1, 0, 20,
                                      1, 0, 1, 44, 1, 1, 1, 44, 0, 0, 0, 0])
        self.assertEqual(packet[-1], sum(packet[1:-1]) % 256)
        self.assertEqual(build_motion_command([0] * 5), [255, 1] + [0] * 33 + [1])

    def test_capture_holds_repeats_and_idle_with_monotonic_time(self):
        clock = [0.0]
        recorder = MotionRecorder(lambda: clock[0])
        recorder.start()
        clock[0] = 1
        recorder.capture([10, 0, 0, 0, 0])
        clock[0] = 2
        recorder.capture([10, 0, 0, 0, 0])  # Same command must not reset its held time.
        clock[0] = 4
        recorder.capture([0] * 5)
        clock[0] = 6
        steps = recorder.finish()
        self.assertEqual([s["duration_ms"] for s in steps], [1000, 3000, 2000])
        self.assertEqual([s["motor_speeds"][0] for s in steps], [0, 10, 0])

    def test_reverse_all_motors_in_reverse_order_and_preserve_durations(self):
        steps = [{"duration_ms": duration, "motor_speeds": speeds,
                  "command": build_motion_command(speeds)} for duration, speeds in
                 [(100, [10, -20, 30, -40, 50]), (250, [0, 300, -300, 0, -10]), (80, [0] * 5)]]
        inverse = reverse_segments(steps)
        self.assertEqual([s["duration_ms"] for s in inverse], [80, 250, 100])
        self.assertEqual(inverse[-1]["motor_speeds"], [-10, 20, -30, 40, -50])
        self.assertEqual(reverse_segments(inverse), steps)
        for motor in range(5):
            self.assertEqual(sum(s["motor_speeds"][motor] * s["duration_ms"] for s in steps),
                             -sum(s["motor_speeds"][motor] * s["duration_ms"] for s in inverse))
        forward, backward = make_recording_pair(steps)
        validate_recording_pair(json.loads(json.dumps(forward)), backward)
        broken = copy.deepcopy(backward)
        broken["segments"][-1]["motor_speeds"][0] = 10
        with self.assertRaises(ValueError):
            validate_recording_pair(forward, broken)
        broken = copy.deepcopy(backward)
        broken["recording_id"] = "different_recording"
        with self.assertRaises(ValueError):
            validate_recording_pair(forward, broken)


class FakeSerial:
    def __init__(self):
        self.is_open = True
        self.sent = []
        self.fail = False
        self.port = "FAKE"

    def write(self, packet):
        if self.fail:
            raise serial.SerialException("disconnected")
        self.sent.append(list(packet))
        return len(packet)

    def close(self):
        self.is_open = False


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        def no_gamepad(window):
            window.radioButton.setChecked(False)
            window.joystick_flag = False
        with patch.object(MyMainWindow, "joystick_init", no_gamepad):
            self.window = MyMainWindow()
        self.window.ser = FakeSerial()
        self.window.ser_flag = False
        self.window._update_recording_controls()

    def tearDown(self):
        self.window.playback_timer.stop()
        self.window.record_status_timer.stop()
        self.window.joystick_timer.stop()
        self.window.deleteLater()
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)

    def recording(self, duration=30, speeds=None):
        speeds = speeds or [10, -20, 30, -40, 50]
        return make_recording_pair([{"duration_ms": duration, "motor_speeds": speeds,
                                     "command": build_motion_command(speeds)}])

    def test_resizing_grows_motor_controls_log_and_robot_together(self):
        window = self.window
        window.resize(1100, 800)
        window.show()
        self.app.processEvents()
        widgets = (window.layoutWidget3, window.plainTextEdit, window.robot_overview)
        before = [window.control_view.transform().mapRect(window.control_proxy.subWidgetRect(widget)).size()
                  for widget in widgets]
        window.resize(1600, 1000)
        self.app.processEvents()
        after = [window.control_view.transform().mapRect(window.control_proxy.subWidgetRect(widget)).size()
                 for widget in widgets]
        for small, large in zip(before, after):
            self.assertGreater(large.width(), small.width())
            self.assertGreater(large.height(), small.height())
        self.assertTrue(window.button_record_start.isVisible())
        for widget, _ in window.robot_overview.items:
            self.assertTrue(window.robot_overview.rect().contains(widget.geometry()))

    def test_record_manual_send_stop_and_finish(self):
        clock = [0.0]
        self.window.recorder = MotionRecorder(lambda: clock[0])
        self.window.start_recording()
        clock[0] = 1
        self.window.spinBox_1.setValue(10)
        self.window.send_cmd()
        clock[0] = 3
        self.window.stop_cmd()
        self.assertTrue(self.window.recorder.active)  # STOP remains a recordable action.
        clock[0] = 4
        self.window.finish_recording()
        steps = self.window.forward_recording["segments"]
        self.assertEqual([s["duration_ms"] for s in steps], [1000, 2000, 1000])
        self.assertEqual(self.window.return_recording["segments"][1]["motor_speeds"], [-10, 0, 0, 0, 0])
        self.assertTrue(self.window.button_record_save.isEnabled())

    def test_timer_playback_excludes_manual_and_finishes_stopped(self):
        self.window.forward_recording, self.window.return_recording = self.recording()
        self.window.start_playback()
        count = len(self.window.ser.sent)
        self.window.send_cmd()
        self.assertFalse(self.window._send_speeds([99] * 5))
        self.assertEqual(len(self.window.ser.sent), count)
        self.assertFalse(self.window.pushButton_send.isEnabled())
        QTest.qWait(100)
        self.assertFalse(self.window.playback_active)
        self.assertEqual(self.window.ser.sent[-1], build_motion_command([0] * 5))
        self.assertTrue(self.window.pushButton_send.isEnabled())

    def test_return_uses_stored_full_speed_and_keyboard_stop(self):
        self.window.forward_recording, self.window.return_recording = self.recording(10000, [300, -300, 0, 40, -20])
        self.window.start_playback(True)
        self.assertEqual(self.window.ser.sent[-1], build_motion_command([-300, 300, 0, -40, 20]))
        self.assertEqual(self.window.spinBox_1.value(), -300)
        event = QKeyEvent(QEvent.KeyPress, Qt.Key_T, Qt.NoModifier)
        self.window.keyPressEvent(event)
        self.assertFalse(self.window.playback_active)
        self.assertFalse(self.window.playback_timer.isActive())
        self.assertEqual(self.window.ser.sent[-1], build_motion_command([0] * 5))
        self.assertEqual(self.window.max_speed, 100)

    def test_gamepad_stop_during_playback(self):
        import pygame
        self.window.forward_recording, self.window.return_recording = self.recording(10000)
        self.window.start_playback()
        stop = pygame.event.Event(pygame.JOYBUTTONDOWN, button=5)
        with patch("joystick_main.pygame.event.get", return_value=[stop]):
            self.window.joystick_control()
        self.assertFalse(self.window.playback_active)
        self.assertEqual(self.window.ser.sent[-1], build_motion_command([0] * 5))

    def test_write_failure_aborts_recording_without_false_completion(self):
        self.window.start_recording()
        self.window.ser.fail = True
        self.window.finish_recording()
        self.assertFalse(self.window.recorder.active)
        self.assertIsNone(self.window.forward_recording)
        self.assertFalse(self.window.button_record_save.isEnabled())
        self.assertIn("通信失败", self.window.record_status.text())

    def test_save_two_files_and_load_matching_pair(self):
        self.window.forward_recording, self.window.return_recording = self.recording()
        self.window.recording_unsaved = True
        with tempfile.TemporaryDirectory() as directory:
            with patch("recording_controls.QFileDialog.getExistingDirectory", return_value=directory):
                self.assertTrue(self.window.save_recording())
            folder = next(Path(directory).iterdir())
            self.assertEqual({f.name for f in folder.iterdir()}, {"forward.json", "return.json"})
            forward = json.loads((folder / "forward.json").read_text(encoding="utf-8"))
            backward = json.loads((folder / "return.json").read_text(encoding="utf-8"))
            validate_recording_pair(forward, backward)
            self.window.forward_recording = self.window.return_recording = None
            with patch("recording_controls.QFileDialog.getOpenFileName", return_value=(str(folder / "forward.json"), "")):
                self.window.load_recording()
            self.assertEqual(self.window.forward_recording, forward)


if __name__ == "__main__":
    unittest.main()
