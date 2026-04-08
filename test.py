import re

def extract_numbers(text):
    numbers = re.findall(r'\w\w', text[2:])
    return numbers

def convert_to_hex(numbers):
    hex_values = []
    for number in numbers:
        hex_value = int(number, 16)
        hex_values.append(hex_value)
    return hex_values

def single_motion_init(id, direction, speed):
    single_motion_cmd = {id: [1, direction]}
    if speed <= 255:
        single_motion_cmd[id].append(0)
        single_motion_cmd[id].append(speed)
    else:
        single_motion_cmd[id].append(speed)
    return single_motion_cmd

def multiple_motion_init(motion_list):
    multiple_motion_list = [[motion_list[i], motion_list[i+1]] for i in range(0, len(motion_list), 2)]
    multiple_motion_cmd = []
    for i in multiple_motion_list:
        single_motion_cmd = single_motion_init(i.index, i[0], i[1])
        print(single_motion_cmd)
        multiple_motion_cmd += single_motion_cmd[i.index]
    print(multiple_motion_cmd)


if __name__ == "__main__":
    # motion_list = [1, 70, 1, 80, 1, 90, 1, 100, 1, 200, 0, 200]
    # multiple_motion_init(motion_list)
    text = input("指令：")
    numbers = extract_numbers(text)
    hex_values = convert_to_hex(numbers)
    print(hex_values)
    int_sum = sum(hex_values)
    hex_sum = hex(int_sum)
    print("总和为  {}".format(hex_sum))
    print("后两位为  {}".format(hex_sum[-2:]))