"""Install native resizing layouts around the generated Designer widgets."""

from PyQt5.QtCore import QRect, QRectF, QSize, Qt
from PyQt5.QtGui import QPainter, QPixmap
from PyQt5.QtWidgets import (QApplication, QFrame, QGraphicsScene, QGraphicsView,
                             QGroupBox, QHBoxLayout, QSizePolicy, QSplitter, QVBoxLayout, QWidget)


class FittedControlView(QGraphicsView):
    """Scale real, interactive Qt controls together, including recording controls."""
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_controls()

    def showEvent(self, event):
        super().showEvent(event)
        self.fit_controls()

    def fit_controls(self):
        if self.scene() is not None:
            self.resetTransform()
            self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)


def install_fitted_view(window, recording_panel):
    body = window.takeCentralWidget()
    canvas = QWidget()
    canvas.setFont(window.font())
    canvas.setObjectName("fullControlCanvas")
    canvas.setFixedSize(1200, 820)
    canvas_layout = QVBoxLayout(canvas)
    canvas_layout.setContentsMargins(0, 0, 0, 0)
    canvas_layout.setSpacing(4)
    canvas_layout.addWidget(body, 1)
    canvas_layout.addWidget(recording_panel)
    view = FittedControlView(window)
    view.setObjectName("fittedControlView")
    view.setFrameShape(QFrame.NoFrame)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    view.setAlignment(Qt.AlignCenter)
    view.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    scene = QGraphicsScene(view)
    scene.setFont(window.font())
    scene.setSceneRect(QRectF(0, 0, 1200, 820))
    view.setScene(scene)
    window.control_proxy = scene.addWidget(canvas)
    window.control_canvas = canvas
    window.control_view = view
    window.setCentralWidget(view)
    window.menuBar().hide()
    window.statusBar().hide()
    window.setMinimumSize(480, 320)
    screen = QApplication.primaryScreen()
    if screen is not None:
        area = screen.availableGeometry()
        window.resize(max(480, min(1200, area.width() - 20)),
                      max(320, min(850, area.height() - 40)))
        window.use_compact_screen = area.width() < 1280 or area.height() < 850


class AspectImage(QWidget):
    def __init__(self, resource, hint, parent=None):
        super().__init__(parent)
        self.pixmap = QPixmap(resource)
        self.hint = QSize(*hint)
        self.setMinimumSize(120, 48)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def sizeHint(self):
        return self.hint

    def paintEvent(self, event):
        if self.pixmap.isNull():
            return
        size = self.pixmap.size().scaled(self.size(), Qt.KeepAspectRatio)
        rect = QRect((self.width() - size.width()) // 2, (self.height() - size.height()) // 2,
                     size.width(), size.height())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(rect, self.pixmap)


class RobotOverview(QWidget):
    """Scale the robot drawing and its five LCD overlays together."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.items = []
        for widget in [window.label] + window.lcdNumber_list:
            rect = widget.geometry().translated(-700, 0)
            widget.setParent(self)
            widget.setMinimumSize(0, 0)
            self.items.append((widget, rect))
        self.setMinimumSize(200, 230)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def sizeHint(self):
        return QSize(351, 400)

    def resizeEvent(self, event):
        scale = min(self.width() / 351, self.height() / 541)
        left = (self.width() - 351 * scale) / 2
        top = (self.height() - 541 * scale) / 2
        for widget, rect in self.items:
            widget.setGeometry(round(left + rect.x() * scale), round(top + rect.y() * scale),
                               max(1, round(rect.width() * scale)), max(1, round(rect.height() * scale)))
        super().resizeEvent(event)


def _group(title, parent):
    box = QGroupBox(title, parent)
    layout = QVBoxLayout(box)
    layout.setContentsMargins(8, 16, 8, 8)
    layout.setSpacing(8)
    return box, layout


def install_responsive_layout(window):
    central = window.centralwidget
    root = QVBoxLayout(central)
    root.setContentsMargins(10, 8, 10, 8)
    root.setSpacing(8)
    toolbar = QHBoxLayout()
    toolbar.addWidget(window.label_15)
    toolbar.addWidget(window.comboBox_speed_threshold)
    toolbar.addStretch()
    window.pushButton_about.setMinimumHeight(32)
    window.pushButton_about.setMaximumHeight(36)
    toolbar.addWidget(window.pushButton_about)
    root.addLayout(toolbar)

    upper = QHBoxLayout()
    upper.setSpacing(10)
    serial_box, serial_layout = _group("串口配置", central)
    serial_box.setMinimumWidth(228)
    window.comboBox_baud.setMinimumWidth(100)
    window.verticalLayout_2.setSpacing(4)
    for index in range(window.verticalLayout_2.count()):
        spacer = window.verticalLayout_2.itemAt(index).spacerItem()
        if spacer is not None:
            spacer.changeSize(0, 3, QSizePolicy.Minimum, QSizePolicy.Fixed)
    for button in (window.pushButton_send, window.pushButton_stop):
        button.setMinimumHeight(44)
    serial_layout.addWidget(window.layoutWidget, 1)
    serial_layout.addWidget(window.layoutWidget2)
    upper.addWidget(serial_box, 2)

    motor_box, motor_layout = _group("电机运动控制", central)
    motor_layout.addWidget(window.layoutWidget3, 1)
    keyboard_row = QHBoxLayout()
    keyboard_row.addWidget(window.label_17)
    keyboard_image = AspectImage(":/icons/icon/keyboard.png", (301, 81), motor_box)
    keyboard_image.setMaximumHeight(90)
    keyboard_row.addWidget(keyboard_image, 1)
    window.label_16.hide()
    motor_layout.addLayout(keyboard_row)
    upper.addWidget(motor_box, 5)

    robot_box, robot_layout = _group("机器人运动速度", central)
    window.label_9.hide()
    window.robot_overview = RobotOverview(window, robot_box)
    robot_layout.addWidget(window.robot_overview)
    upper.addWidget(robot_box, 3)
    root.addLayout(upper, 5)

    lower = QSplitter(Qt.Horizontal, central)
    lower.setChildrenCollapsible(False)
    log_box, log_layout = _group("操作日志", lower)
    window.plainTextEdit.setMinimumSize(220, 90)
    log_layout.addWidget(window.plainTextEdit)
    help_box, help_layout = _group("手柄控制方法", lower)
    help_image = AspectImage(":/icons/icon/joysticks.png", (631, 281), help_box)
    help_image.setMinimumSize(260, 100)
    help_layout.addWidget(help_image)
    window.layoutWidget1.hide()
    lower.addWidget(log_box)
    lower.addWidget(help_box)
    lower.setStretchFactor(0, 1)
    lower.setStretchFactor(1, 1)
    lower.setSizes([530, 630])
    root.addWidget(lower, 3)
