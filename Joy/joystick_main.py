import sys
import serial
import time
import datetime
from pathlib import Path

from PyQt5.QtWidgets import QMainWindow, QApplication, QWidget, QMessageBox, QDialog, QComboBox
from PyQt5.QtCore import QTimer, QUrl, Qt
from PyQt5.QtGui import QDesktopServices

from IIR_Test import Ui_MainWindow
from author_dialog import Ui_Dialog
from recording_controls import MotionRecordingMixin
from startup_control import StartupControlMixin
from serial_ports import discover_serial_ports, DEFAULT_LINUX_PORT
from app_paths import APP_VERSION, recordings_directory
import pygame



class ChildWindow(QDialog, Ui_Dialog):
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.commandLinkButton.clicked.connect(lambda: self.open_url("https://ychooo.netlify.app/"))

    def open_url(self, url_str):

        url = QUrl(url_str)
        if url.isValid():
            QDesktopServices.openUrl(url)
        else:
            print(f"无效的 URL：{url_str}")  # 调试信息


class MyMainWindow(StartupControlMixin, MotionRecordingMixin, QMainWindow, Ui_MainWindow):
    def __init__(self, parent=None, enable_joystick=True):
        super(MyMainWindow, self).__init__(parent)
        self.setupUi(self)

        # 1:旋转, 2：左臂, 3：右臂, 4：行走, 5：升降
        self.spinBox_list = [self.spinBox_1, self.spinBox_2, self.spinBox_3, self.spinBox_4, self.spinBox_5]
        self.slider_list = [self.horizontalSlider_1, self.horizontalSlider_2, self.horizontalSlider_3,
                            self.horizontalSlider_4, self.horizontalSlider_5]
        self.lcdNumber_list = [self.lcdNumber_1, self.lcdNumber_2, self.lcdNumber_3, self.lcdNumber_4, self.lcdNumber_5]
        self.current_index = 0

        resource_dir = Path(__file__).resolve().parent
        with open(resource_dir / "QSS/Default_SpinBox.qss", "r", encoding="utf-8") as default_f:
            self.default_spinbox = default_f.read()
        with open(resource_dir / "QSS/Choosed_SpinBox.qss", "r", encoding="utf-8") as choosed_f:
            self.choosed_spinbox = choosed_f.read()

        with open(resource_dir / "QSS/Default_PushButton.qss", "r", encoding="utf-8") as default_p:
            self.default_pushbutton = default_p.read()
        with open(resource_dir / "QSS/Pressed_PushButton.css", "r", encoding="utf-8") as pressed_p:
            self.pressed_pushbutton = pressed_p.read()

        self.stop_list = [255, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                          0, 0, 0, 0, 1]
        self.start_cmd = [255, 1, 0]
        self.end_cmd = [0 for i in range(8)]
        self.motion_list_init = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
        self.motion_list = self.motion_list_init
        self.motion_speed = [0 for i in range(5)]
        self.multiple_motion_cmd = self.check_cmd = self.cmd = []

        self.ser = serial.Serial()
        self.ser.port = None
        self.ser.baudrate = 115200
        self.ser.write_timeout = 0.5
        if sys.platform.startswith("linux"):
            self.ser.exclusive = True
        self.ser_flag = True
        self.parity_dict = {"None": serial.PARITY_NONE, "Odd": serial.PARITY_ODD, "Even": serial.PARITY_EVEN}
        self.stopbit_dict = {"1": serial.STOPBITS_ONE, "1.5": serial.STOPBITS_ONE_POINT_FIVE, "2": serial.STOPBITS_TWO}

        # 定时器接收数据
        self.joystick_timer = QTimer(self)
        self.joystick_timer.timeout.connect(self.joystick_control)
        self.radioButton.setChecked(True)
        self.joystick_flag = True

        self.speed_threshold = ['50', '100', '150', '200', '250', '300']
        self.speed_index = 1
        self.max_speed = int(self.speed_threshold[self.speed_index])
        self.comboBox_speed_threshold.setCurrentIndex(self.speed_index)

        self.plainTextEdit.setReadOnly(True)

        self.axis_motion = {0: 4, 1: 5, 2: 1, 4: 2, 5: 3}
        self.init_recording_controls()

        if enable_joystick and self.radioButton.isChecked():
            self.pushButton_send.setEnabled(False)
            self.joystick_init()
        else:
            self.radioButton.setChecked(False)
            self.joystick_flag = False
            self.pushButton_send.setEnabled(True)

        self.init()
        self.comboBox_serial.setEditable(True)
        self.comboBox_serial.setInsertPolicy(QComboBox.NoInsert)
        self.speed_threshold_change()
        self.check_port()

    def init(self):

        # 串口检测按钮
        self.pushButton_check.clicked.connect(self.check_port)
        # 串口打开按钮
        self.pushButton_open.clicked.connect(self.open_port)

        self.radioButton.toggled.connect(self.joystick_flag_reset)

        self.pushButton_send.clicked.connect(self.send_cmd)
        self.pushButton_stop.clicked.connect(self.stop_cmd)

        self.pushButton_about.clicked.connect(self.show_about)

        self.comboBox_speed_threshold.currentIndexChanged.connect(self.speed_threshold_change)

        for id, slider in enumerate(self.slider_list):
            slider.valueChanged.connect(self.spinBox_list[id].setValue)

        for id, spinbox in enumerate(self.spinBox_list):
            spinbox.valueChanged.connect(self.slider_list[id].setValue)

    def show_about(self):
        self.about = ChildWindow()
        self.about.show()
        self.about.exec_()

    def check_port(self):
        # 检测所有存在的串口，将信息存储在字典中
        self.Com_Dict = {}

        port_list = discover_serial_ports()
        previous_port = self.comboBox_serial.currentText()
        self.comboBox_serial.clear()
        for port in port_list:
            self.Com_Dict["%s" % port[0]] = "%s" % port[1]
            self.comboBox_serial.addItem(port[0])
            self.comboBox_serial.setItemData(self.comboBox_serial.count() - 1, port.description, Qt.ToolTipRole)
            msg_check = f"------检测到串口：{port[0]} {port[1]}-----"
            print(msg_check)
            self.plainTextEdit.appendPlainText(msg_check)
        # 无串口判断
        preferred_port = previous_port
        if sys.platform.startswith("linux") and not preferred_port.startswith("/dev/"):
            preferred_port = DEFAULT_LINUX_PORT
        if sys.platform.startswith("linux") and preferred_port.startswith("/dev/"):
            if self.comboBox_serial.findText(preferred_port) < 0:
                self.comboBox_serial.insertItem(0, preferred_port)
                self.comboBox_serial.setItemData(0, "未检测到设备；可尝试直接打开以查看系统错误。", Qt.ToolTipRole)
            self.comboBox_serial.setCurrentText(preferred_port)
        if len(self.Com_Dict) == 0:
            if not sys.platform.startswith("linux"):
                self.comboBox_serial.setEditText("")
            self.plainTextEdit.appendPlainText("未检测到串口，请检查连接、供电或 USB 转串口驱动。")
        elif previous_port in self.Com_Dict and not sys.platform.startswith("linux"):
            self.comboBox_serial.setCurrentText(previous_port)

    def open_port(self):
        if self.ser_flag:
            selected = self.comboBox_serial.currentText().strip()
            direct_port = ((sys.platform.startswith("linux") and selected.startswith("/dev/") and ".." not in selected)
                           or (sys.platform == "win32" and selected.upper().startswith("COM") and selected[3:].isdigit()))
            if selected not in self.Com_Dict and not direct_port:
                QMessageBox.warning(self, "没有可用串口", "请选择串口或输入 /dev/ttyUSB0 等设备路径后打开。")
                return
            self.ser.port = selected  # 允许手动打开，检测结果不再作为唯一依据。
            self.ser.baudrate = int(self.comboBox_baud.currentText())  # 波特率
            self.ser.bytesize = int(self.comboBox_databit.currentText())
            self.ser.parity = self.parity_dict[self.comboBox_checkbit.currentText()]
            self.ser.stopbits = self.stopbit_dict[self.comboBox_stopbit.currentText()]
            self.ser.timeout = 0.5
            # print(self.ser.port, self.ser.baudrate, self.ser.parity, self.ser.stopbits)
            try:
                self.ser.open()
            except (serial.SerialException, OSError) as exc:
                QMessageBox.warning(self, "打开串口失败", "{}\n{}\n设备不存在请检查 USB/驱动；权限不足请重新执行权限配置并注销登录。".format(self.ser.port, exc))
                return
            self.get_current_time()
            serial_open_msg = f"------------------串口:{self.ser.port}打开成功------------------"
            print(serial_open_msg)
            self.plainTextEdit.appendPlainText(serial_open_msg)
            self.ser_flag = False
            self.pushButton_open.setEnabled(True)
            self.pushButton_open.setText("关闭串口")
        else:
            self.shutdown_motion()
            self.ser.close()
            self.get_current_time()
            serial_close_msg = f"------------------串口:{self.ser.port}关闭成功------------------"
            print(serial_close_msg)
            self.plainTextEdit.appendPlainText(serial_close_msg)
            self.ser_flag = True
            self.pushButton_open.setEnabled(True)
            self.pushButton_open.setText("打开串口")
        self._update_recording_controls()

    def handle_motion_list(self, motion_speed):
        motion_list = [0 for i in range(12)]
        for index, speed in enumerate(motion_speed):
            if speed >= 0:
                motion_list[2 * (index + 1)] = 0
            else:
                motion_list[2 * (index + 1)] = 1
            motion_list[2 * (index + 1) + 1] = abs(speed)

        return motion_list

    def speed_threshold_change(self):
        self.speed_index = self.comboBox_speed_threshold.currentIndex()
        self.max_speed = int(self.speed_threshold[self.speed_index])

        for i in range(len(self.slider_list)):
            self.slider_list[i].setMaximum(self.max_speed)
            self.slider_list[i].setMinimum(-self.max_speed)
            self.spinBox_list[i].setMaximum(self.max_speed)
            self.spinBox_list[i].setMinimum(-self.max_speed)

    def single_motion_init(self, flag, id, direction, speed):
        single_motion_cmd = {id: [flag, direction]}
        if speed <= 255:
            single_motion_cmd[id].append(0)
            single_motion_cmd[id].append(speed)
        else:
            high_byte = (speed >> 8) & 0xFF
            low_byte = speed & 0xFF
            single_motion_cmd[id].append(high_byte)
            single_motion_cmd[id].append(low_byte)
        return single_motion_cmd

    def multiple_motion_init(self, motion_list):
        multiple_motion_list = [[motion_list[i], motion_list[i + 1]] for i in range(0, len(motion_list), 2)]
        flag = 1
        multiple_motion_cmd = []
        for index, i in enumerate(multiple_motion_list):
            if i[0] == 0 and i[1] == 0:
                flag = 0
            else:
                flag = 1
            single_motion_cmd = self.single_motion_init(flag, index, i[0], i[1])
            multiple_motion_cmd += single_motion_cmd[index]
        return multiple_motion_cmd

    def check_calc(self, non_check_cmd):
        cmd_sum = sum(non_check_cmd[1:])
        check_cmd_hex = hex(cmd_sum)[-2:]
        if cmd_sum < 16:
            check_cmd_hex = hex(cmd_sum)[-1:]
        else:
            check_cmd_hex = hex(cmd_sum)[-2:]
        check_cmd = [int(check_cmd_hex, 16)]
        # print(check_cmd)
        return check_cmd

    def send_cmd(self):
        if self.playback_active:
            return
        if not self._require_connection():
            return
        speeds = [spin.value() for spin in self.spinBox_list]
        if self._send_speeds(speeds):
            self._show_motor_speeds(speeds)
            self._motion_log(f"---------------------------发送指令---------------------------\n {self.cmd}")

    def stop_cmd(self):
        if self.playback_active:
            self.stop_playback()
            return
        if self._require_connection() and self._send_speeds([0] * 5):
            self._show_motor_speeds([0] * 5)
            self._motion_log("------------------------停止指令已发送-----------------------")

    def joystick_flag_reset(self):
        if self.playback_active:
            return
        if self.joystick_flag:
            self.joystick_flag = False
            msg_joystick_control = "------------------------关闭手柄控制-----------------------"
            self.get_current_time()
            print(msg_joystick_control)
            self.plainTextEdit.appendPlainText(msg_joystick_control)
            self.pushButton_send.setEnabled(True)
            self.joystick_timer.stop()
        else:
            self.joystick_flag = True
            msg_joystick_control = "------------------------开启手柄控制-----------------------"
            self.get_current_time()
            print(msg_joystick_control)
            self.plainTextEdit.appendPlainText(msg_joystick_control)
            self.pushButton_send.setEnabled(False)
            self.joystick_init()

    def joystick_init(self):
        pygame.display.init()
        pygame.joystick.init()
        self.joystick_count = pygame.joystick.get_count()
        if self.joystick_count > 0:
            # 获取第一个游戏手柄
            self.joystick = pygame.joystick.Joystick(0)
            self.joystick.init()
            self.joystick_timer.start(10)
            msg_joystick_connect = f"------已连接游戏手柄: {self.joystick.get_name()}-------"
            self.get_current_time()
            print(msg_joystick_connect)
            self.plainTextEdit.appendPlainText(msg_joystick_connect)
        else:
            self.radioButton.setChecked(False)
            self.joystick_flag = False
            self.pushButton_send.setEnabled(True)
            self.joystick_timer.stop()
            msg_exec = "未检测到游戏手柄，已切换为键盘/手动控制。"
            self.get_current_time()
            print(msg_exec)
            self.plainTextEdit.appendPlainText(msg_exec)

    def set_speed_threshold(self):
        if self.speed_index >= len(self.speed_threshold):
            self.speed_index = 0
        if self.speed_index < 0:
            self.speed_index = len(self.speed_threshold) - 1
        self.comboBox_speed_threshold.setCurrentIndex(self.speed_index)

    def joystick_control(self):
        if self.playback_active:
            # Keep the existing gamepad STOP/exit buttons working during replay.
            for event in pygame.event.get():
                if event.type == pygame.JOYBUTTONDOWN:
                    if event.button == 5:
                        self.stop_cmd()
                        return
                    if event.button == 1:
                        self.close()
                        return
            return
        self.motion_list, self.motion_speed = self.motion_list_reset(self.joystick, self.motion_list, self.motion_speed)
        self.multiple_motion_cmd = self.multiple_motion_init(self.motion_list)
        self.check_cmd = self.check_calc(self.start_cmd + self.multiple_motion_cmd + self.end_cmd)
        self.cmd = self.start_cmd + self.multiple_motion_cmd + self.end_cmd + self.check_cmd
        for i in range(len(self.motion_speed)):
            self.spinBox_list[i].setValue(self.motion_speed[i])
        for event in pygame.event.get():
            if event.type == pygame.JOYBUTTONDOWN:
                if event.button == 9:
                    self.pushButton_check.click()
                if event.button == 0:
                    self.pushButton_open.click()
                if event.button == 1:
                    self.close()
                    return
                if event.button == 2:
                    self.speed_index += 1
                    self.set_speed_threshold()
                if event.button == 3:
                    self.speed_index -= 1
                    self.set_speed_threshold()
                if event.button == 4:
                    self.send_cmd()
                if event.button == 5:
                    self.stop_cmd()


            elif event.type == pygame.JOYAXISMOTION:
                if event.axis == 0 or event.axis == 1:
                    axis0_value = self.joystick.get_axis(0)
                    axis1_value = self.joystick.get_axis(1)
                    if abs(axis0_value) >= abs(axis1_value):
                        self.motion_speed[3] = self.motion_speed_calc(0, axis0_value, self.max_speed, self.axis_motion)
                        if self.motion_speed[3] >= 0:
                            self.motion_list[8] = 0
                        else:
                            self.motion_list[8] = 1
                        self.motion_list[9] = abs(self.motion_speed[3])
                        self.spinBox_4.setValue(self.motion_speed[3])
                    else:
                        self.motion_speed[4] = self.motion_speed_calc(1, axis1_value, self.max_speed, self.axis_motion)
                        if self.motion_speed[4] >= 0:
                            self.motion_list[10] = 0
                        else:
                            self.motion_list[10] = 1
                        self.motion_list[11] = abs(self.motion_speed[4])
                        self.spinBox_5.setValue(self.motion_speed[4])
                if event.axis == 2 or event.axis == 3:
                    axis2_value = self.joystick.get_axis(2)
                    axis3_value = self.joystick.get_axis(3)
                    if abs(axis2_value) > abs(axis3_value):
                        self.motion_speed[0] = self.motion_speed_calc(2, axis2_value, self.max_speed, self.axis_motion)
                        if self.motion_speed[0] >= 0:
                            self.motion_list[2] = 0
                        else:
                            self.motion_list[2] = 1
                        self.motion_list[3] = abs(self.motion_speed[0])
                        self.spinBox_1.setValue(self.motion_speed[0])
                    else:
                        self.motion_speed[0] = 0
                        self.motion_list[2], self.motion_list[3] = 0, 0
                if event.axis == 4:
                    axis4_value = self.joystick.get_axis(4)
                    if axis4_value == -1:
                        continue
                    self.motion_speed[1] = self.motion_speed_calc(4, axis4_value, self.max_speed, self.axis_motion)
                    if self.motion_speed[1] >= 0:
                        self.motion_list[4] = 0
                    else:
                        self.motion_list[4] = 1
                    self.motion_list[5] = abs(self.motion_speed[1])
                    self.spinBox_2.setValue(self.motion_speed[1])
                if event.axis == 5:
                    axis5_value = self.joystick.get_axis(5)
                    if axis5_value == -1:
                        continue
                    self.motion_speed[2] = self.motion_speed_calc(5, axis5_value, self.max_speed, self.axis_motion)
                    if self.motion_speed[2] >= 0:
                        self.motion_list[6] = 0
                    else:
                        self.motion_list[6] = 1
                    self.motion_list[7] = abs(self.motion_speed[2])
                    self.spinBox_3.setValue(self.motion_speed[2])
            # print("motion_list:", self.motion_list)
            self.multiple_motion_cmd = self.multiple_motion_init(self.motion_list)
            # print("multiple_motion_cmd:", self.multiple_motion_cmd)
            self.check_cmd = self.check_calc(self.start_cmd + self.multiple_motion_cmd + self.end_cmd)
            self.cmd = self.start_cmd + self.multiple_motion_cmd + self.end_cmd + self.check_cmd

    def motion_list_reset(self, joystick, motion_list, motion_speed):
        axis0_value = joystick.get_axis(0)
        axis1_value = joystick.get_axis(1)
        axis4_value = joystick.get_axis(4)
        axis5_value = joystick.get_axis(5)
        if axis0_value == 0:
            motion_speed[3] = 0
            motion_list[8], motion_list[9] = 0, 0
        if axis1_value == 0:
            motion_speed[4] = 0
            motion_list[10], motion_list[11] = 0, 0
        if axis4_value == -1:
            motion_speed[1] = 0
            motion_list[4], motion_list[5] = 0, 0
        if axis5_value == -1:
            motion_speed[2] = 0
            motion_list[6], motion_list[7] = 0, 0
        return motion_list, motion_speed

    def motion_speed_calc(self, axis_id, axis_value, max_speed, motion_id):
        axis_value = round(axis_value, 2)
        # print(f"axis id is {axis_id}, value is {axis_value}")
        motion_speed = int(axis_value * max_speed)
        # print(f"The speed of the ID:{motion_id[axis_id]} motion is {motion_speed}")
        return motion_speed


    def update_selected_style(self):
        """更新选中控件的样式（高亮背景）"""
        for idx, spin in enumerate(self.spinBox_list):
            if idx == self.current_index:
                spin.setStyleSheet(self.choosed_spinbox)
            else:
                spin.setStyleSheet(self.default_spinbox)

    def keyPressEvent(self, event):
        if self.playback_active:
            if event.key() == Qt.Key_T:
                self.stop_cmd()
            elif event.key() == Qt.Key_X:
                self.close()
            event.accept()
            return
        spin_count = len(self.spinBox_list)  # SpinBox总数
        current_spin = self.spinBox_list[self.current_index]  # 当前选中的SpinBox
        # 1. W键：索引递增（切换到下一个SpinBox）
        if event.key() == Qt.Key_W:
            self.current_index = (self.current_index - 1) % spin_count  # 循环切换（可改为边界限制）
            self.update_selected_style()

        # 2. S键：索引递减（切换到上一个SpinBox）
        elif event.key() == Qt.Key_S:
            self.current_index = (self.current_index + 1) % spin_count  # 循环切换
            self.update_selected_style()

        # 3. A键：当前数值-10
        elif event.key() == Qt.Key_A:
            current_value = current_spin.value()
            current_spin.setValue(current_value - 10)  # 减10（SpinBox会自动限制在min~max内）

        # 4. D键：当前数值+1
        elif event.key() == Qt.Key_D:
            current_value = current_spin.value()
            current_spin.setValue(current_value + 10)
        elif event.key() == Qt.Key_C:
            self.pushButton_check.click()
        elif event.key() == Qt.Key_F:
            self.pushButton_open.click()
        elif event.key() == Qt.Key_Q:
            self.speed_index += 1
            self.set_speed_threshold()
        elif event.key() == Qt.Key_E:
            self.speed_index -= 1
            self.set_speed_threshold()
        elif event.key() == Qt.Key_R:
            self.pushButton_send.click()
        elif event.key() == Qt.Key_T:
            self.pushButton_stop.click()
        elif event.key() == Qt.Key_X:
            self.close()
            return
        # 其他按键不处理
        super().keyPressEvent(event)

    def get_current_time(self):
        timestamp = time.time()
        current_time = str(datetime.datetime.fromtimestamp(timestamp))[:-3]
        msg_current_time = f"[{current_time}]"
        print(msg_current_time)
        self.plainTextEdit.appendPlainText(msg_current_time)

    def closeEvent(self, event):
        self.shutdown_motion()
        quitMsgBox = QMessageBox()
        quitMsgBox.setWindowTitle('确认提示')
        quitMsgBox.setText('你确认退出吗？')
        quitMsgBox.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        buttonY = quitMsgBox.button(QMessageBox.Yes)
        buttonY.setText('确定')
        buttonN = quitMsgBox.button(QMessageBox.No)
        buttonN.setText('取消')
        with self.pause_gamepad_for_dialog():
            quitMsgBox.exec_()
        if quitMsgBox.clickedButton() == buttonY:
            if not self._confirm_replace_recording():
                event.ignore()
                return
            timestamp = time.time()
            exec_time = str(datetime.datetime.fromtimestamp(timestamp))[:-3]
            msg_exec_time = f"[{exec_time}]"
            if self.ser_flag is False:
                if self.joystick_flag:
                    self.joystick_timer.stop()
                self.ser.close()
                print(msg_exec_time)
                print(f"------------------串口:{self.ser.port}关闭成功------------------")
            self.joystick_timer.stop()
            self.record_status_timer.stop()
            event.accept()
            print(msg_exec_time)
            print("-----------------------界面退出-----------------------")
        else:
            event.ignore()


if __name__ == "__main__":
    import argparse
    import json
    import os
    import tempfile
    from PyQt5.QtCore import qVersion
    from PyQt5.QtGui import QPixmap

    parser = argparse.ArgumentParser(description="巡检机器人调试软件")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--self-check", metavar="REPORT_JSON", help="检查界面资源后退出，不打开机器人串口")
    mode.add_argument("--startup-config", metavar="JSON", help="登录桌面后自动连接串口并初始化（会使机器人运动）")
    mode.add_argument("--prepare-startup-config", metavar="JSON", help="创建或升级外部启动配置，不打开界面或串口")
    parser.add_argument("--baudrate", type=int, help="准备启动配置时覆盖串口波特率")
    options, qt_arguments = parser.parse_known_args()
    if options.prepare_startup_config:
        from startup_profile import prepare_profile
        try:
            profile = prepare_profile(options.prepare_startup_config, options.baudrate)
        except (OSError, ValueError) as exc:
            sys.exit("启动配置未修改：{}".format(exc))
        sys.exit(0)
    if options.baudrate is not None:
        parser.error("--baudrate 仅用于 --prepare-startup-config")
    if options.self_check:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([sys.argv[0]] + qt_arguments)
    app.setApplicationName("TrackedInspectionRobot")
    app.setApplicationVersion(APP_VERSION)
    if options.startup_config:
        from PyQt5.QtCore import QLockFile
        from app_paths import application_data_directory
        lock_dir = application_data_directory()
        lock_dir.mkdir(parents=True, exist_ok=True)
        startup_lock = QLockFile(str(lock_dir / "login-startup.lock"))
        startup_lock.setStaleLockTime(0)
        if not startup_lock.tryLock(0):
            sys.exit("登录自启动软件已经运行，跳过重复启动。")
    myWin = MyMainWindow(enable_joystick=not bool(options.self_check))
    if getattr(myWin, "use_compact_screen", False) and not options.self_check:
        myWin.showMaximized()
    else:
        myWin.show()
    if options.startup_config:
        myWin.start_login_initialization(options.startup_config)
    if options.self_check:
        app.processEvents()
        directory = recordings_directory()
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=str(directory)) as probe:
            probe.write(b"write check")
        report = {
            "version": APP_VERSION,
            "qt_version": qVersion(),
            "frozen": bool(getattr(sys, "frozen", False)),
            "qss_files_present": all((Path(__file__).resolve().parent / "QSS" / name).is_file()
                                     for name in ("Default_SpinBox.qss", "Choosed_SpinBox.qss",
                                                  "Default_PushButton.qss", "Pressed_PushButton.css")),
            "robot_image_present": not QPixmap(":/icons/icon/robot.png").isNull(),
            "recordings_directory": str(directory),
            "recordings_directory_writable": True,
            "recording_controls_present": hasattr(myWin, "button_record_return"),
            "detected_ports": list(myWin.Com_Dict),
            "serial_opened": myWin.ser.is_open,
        }
        Path(options.self_check).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        sys.exit(0 if report["qss_files_present"] and report["robot_image_present"]
                 and report["recording_controls_present"] and not report["serial_opened"] else 1)
    import signal
    app.aboutToQuit.connect(myWin.shutdown_motion)
    signal.signal(signal.SIGTERM, lambda signum, frame: app.quit())
    signal.signal(signal.SIGINT, lambda signum, frame: app.quit())
    sys.exit(app.exec_())
