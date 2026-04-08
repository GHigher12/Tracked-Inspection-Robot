import re
import time
import serial
import pygame



def convert_to_hex(numbers):
    hex_values = []
    for number in numbers:
        hex_value = int(number, 16)
        hex_values.append(hex_value)
    return hex_values

def single_motion_init(flag, id, direction, speed):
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

def multiple_motion_init(motion_list):
    multiple_motion_list = [[motion_list[i], motion_list[i+1]] for i in range(0, len(motion_list), 2)]
    flag = 1
    # print("flag:", flag)
    # print("multiple_motion_list:", multiple_motion_list)
    multiple_motion_cmd = []
    for i in multiple_motion_list:
        if i[0] == 0 and i[1] == 0:
            flag = 0
        else:
            flag = 1
        single_motion_cmd = single_motion_init(flag, i.index, i[0], i[1])
        # print(single_motion_cmd)
        multiple_motion_cmd += single_motion_cmd[i.index]
    # print(f"multiple_motion_cmd is {multiple_motion_cmd}")
    return multiple_motion_cmd


def check_calc(non_check_cmd):
    cmd_sum = sum(non_check_cmd[1:])
    check_cmd_hex = hex(cmd_sum)[-2:]
    if cmd_sum < 16:
        check_cmd_hex = hex(cmd_sum)[-1:]
    else:
        check_cmd_hex = hex(cmd_sum)[-2:]
    check_cmd = [int(check_cmd_hex, 16)]
    # print(check_cmd)
    return check_cmd

def motion_speed_calc(axis_id, axis_value, max_speed, motion_id):
    axis_value = round(axis_value, 2)
    print(f"axis id is {axis_id}, value is {axis_value}")
    motion_speed = int(axis_value * max_speed)
    print(f"The speed of the ID:{motion_id[axis_id]} motion is {motion_speed}")
    return motion_speed

def motion_list_reset(joystick, motion_list):
    axis0_value = joystick.get_axis(0)
    axis1_value = joystick.get_axis(1)
    axis4_value = joystick.get_axis(4)
    axis5_value = joystick.get_axis(5)
    if axis0_value == 0:
        motion_list[8], motion_list[9] = 0, 0
    if axis1_value == 0:
        motion_list[10], motion_list[11] = 0, 0
    if axis4_value == -1:
        motion_list[4], motion_list[5] = 0, 0
    if axis5_value == -1:
        motion_list[6], motion_list[7] = 0, 0
    return motion_list


if __name__ == '__main__':
    port = 'COM1'  # 串口号
    baud = 115200  # 波特率
    ser = serial.Serial(port, baud, timeout=0.5)
    motion_list_init = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]

    start_cmd = [255, 1, 0]
    end_cmd = [0 for i in range(8)]

    max_speed = 100
    stop_list = [255, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                          0, 0, 0, 0, 1]
    # 1:旋转, 2：左臂, 3：右臂, 4：行走, 5：升降
    motion1_speed, motion2_speed, motion3_speed, motion4_speed, motion5_speed = 0, 0, 0 ,0 ,0
    # key: axis, value: motion_id
    axis_motion = {0: 4, 1: 5, 2: 1, 4: 2, 5: 3}
    multiple_motion_init_cmd = []
    check_cmd = []
    cmd = stop_list
    motion_list = motion_list_init
    # 初始化 pygame
    pygame.init()
    # 初始化游戏手柄
    pygame.joystick.init()
    # 获取游戏手柄数量
    joystick_count = pygame.joystick.get_count()
    try:
        if joystick_count > 0:
            # 获取第一个游戏手柄
            joystick = pygame.joystick.Joystick(0)
            joystick.init()
            print(f"------已连接游戏手柄: {joystick.get_name()}-------")
            try:
                flag = ser.isOpen()
                if flag:
                    print(f"------------------串口打开成功:{port}------------------")
                    while True:
                        motion_list = motion_list_reset(joystick, motion_list)
                        for event in pygame.event.get():
                            # if event.type == pygame.QUIT:
                            #     running = False
                            if event.type == pygame.JOYBUTTONDOWN:
                                if event.button == 4:
                                    print("**************************************")
                                    print(f"send cmd is {cmd}")
                                    send_cmd = bytes(cmd)
                                    ser.write(send_cmd)
                                if event.button == 5:
                                    motion_list = motion_list_init
                                    print(f"motion_list is init {motion_list}")
                                    stop_cmd = bytes(stop_list)
                                    ser.write(bytes(stop_cmd))

                            elif event.type == pygame.JOYAXISMOTION:
                                if event.axis == 0 or event.axis == 1:
                                    axis0_value = joystick.get_axis(0)
                                    axis1_value = joystick.get_axis(1)
                                    if abs(axis0_value) >= abs(axis1_value):
                                        motion4_speed = motion_speed_calc(0, axis0_value, max_speed, axis_motion)
                                        if motion4_speed >= 0:
                                            motion_list[8] = 0
                                        else:
                                            motion_list[8] = 1
                                        motion_list[9] = abs(motion4_speed)
                                    else:
                                        motion5_speed = motion_speed_calc(1, axis1_value, max_speed, axis_motion)
                                        if motion5_speed >= 0:
                                            motion_list[10] = 0
                                        else:
                                            motion_list[10] = 1
                                        motion_list[11] = abs(motion5_speed)
                                if event.axis == 2 or event.axis == 3:
                                    axis2_value = joystick.get_axis(2)
                                    axis3_value = joystick.get_axis(3)
                                    if abs(axis2_value) > abs(axis3_value):
                                        motion1_speed = motion_speed_calc(2, axis2_value, max_speed, axis_motion)
                                        if motion1_speed >= 0:
                                            motion_list[2] = 0
                                        else:
                                            motion_list[2] = 1
                                        motion_list[3] = abs(motion1_speed)
                                    else:
                                        motion_list[2], motion_list[3] = 0, 0
                                if event.axis == 4:
                                    axis4_value = joystick.get_axis(4)
                                    if axis4_value == -1:
                                        continue
                                    motion2_speed = motion_speed_calc(4, axis4_value, max_speed, axis_motion)
                                    if motion2_speed >= 0:
                                        motion_list[4] = 0
                                    else:
                                        motion_list[4] = 1
                                    motion_list[5] = abs(motion2_speed)
                                if event.axis == 5:
                                    axis5_value = joystick.get_axis(5)
                                    if axis5_value == -1:
                                        continue
                                    motion3_speed = motion_speed_calc(5, axis5_value, max_speed, axis_motion)
                                    if motion3_speed >= 0:
                                        motion_list[6] = 0
                                    else:
                                        motion_list[6] = 1
                                    motion_list[7] = abs(motion3_speed)

                            multiple_motion_cmd = multiple_motion_init(motion_list)
                            print(f"multiple_motion_cmd is {multiple_motion_cmd}")
                            check_cmd = check_calc(start_cmd + multiple_motion_cmd + end_cmd)
                            cmd = start_cmd + multiple_motion_cmd + end_cmd + check_cmd
                            # print(motion_list)
                            # print(f"cmd is {cmd}")
            except Exception as exc:
                print(f"------------------串口打开失败:{port}------------------")
                print(exc)
    except:
        print("未检测到游戏手柄")