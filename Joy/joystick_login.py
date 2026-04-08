import login
import sys
from PyQt5.QtWidgets import QApplication, QMainWindow

if __name__ == '__main__':
    app = QApplication(sys.argv)
    win = QMainWindow()
    loginUi = login.Ui_login_MainWindow()
    loginUi.setupUi(win)
    loginUi.widget_2.hide()
    def change_widget1():
        loginUi.widget_1.hide()
        loginUi.widget_2.show()
    def change_widget2():
        loginUi.widget_2.hide()
        loginUi.widget_1.show()
    loginUi.pushButton_tab_1.clicked.connect(change_widget2)
    loginUi.pushButton_tab_2.clicked.connect(change_widget1)
    win.show()
    sys.exit(app.exec_())
