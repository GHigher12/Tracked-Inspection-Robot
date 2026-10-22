from Joy.serial_ports import discover_serial_ports


ports_list = discover_serial_ports()
print(ports_list)
if len(ports_list) <= 0:
    print("无串口设备。")
else:
    print("可用的串口设备如下：")
    for comport in ports_list:
        print(list(comport)[0], list(comport)[1])
