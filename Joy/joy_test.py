import pygame

# 初始化 pygame
pygame.init()

# 初始化游戏手柄
pygame.joystick.init()

# 获取游戏手柄数量
joystick_count = pygame.joystick.get_count()

if joystick_count > 0:
    # 获取第一个游戏手柄
    joystick = pygame.joystick.Joystick(0)
    joystick.init()

    print(f"已连接游戏手柄: {joystick.get_name()}")

    # 主循环
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.JOYBUTTONDOWN:
                print(type(event.button))
                print(f"按钮 {event.button} 被按下")
            elif event.type == pygame.JOYBUTTONUP:
                print(f"按钮 {event.button} 被释放")
            elif event.type == pygame.JOYAXISMOTION:
                print(f"摇杆 {event.axis} 的值为: {event.value}")

    # 退出 pygame
    pygame.quit()
else:
    print("未检测到游戏手柄")