import serial
import serial.tools.list_ports


ports_list = list(serial.tools.list_ports.comports())
print(ports_list)
if len(ports_list) <= 0:
    print("无串口设备。")
else:
    print("可用的串口设备如下：")
    for comport in ports_list:
        print(list(comport)[0], list(comport)[1])