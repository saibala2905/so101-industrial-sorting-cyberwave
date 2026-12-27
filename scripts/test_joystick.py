import time
import pygame

pygame.init()
pygame.joystick.init()

count = pygame.joystick.get_count()
if count == 0:
    print("No joystick detected. Check the USB dongle and make sure the controller is powered on.")
    raise SystemExit(1)

js = pygame.joystick.Joystick(0)
js.init()
print(f"Connected: {js.get_name()}")
print(f"Axes: {js.get_numaxes()} | Buttons: {js.get_numbuttons()} | Hats (D-pad): {js.get_numhats()}")
print("Move sticks, press triggers, and hit buttons to see their indices. Press Ctrl+C to quit.\n")

try:
    while True:
        pygame.event.pump()
        axes = [round(js.get_axis(i), 2) for i in range(js.get_numaxes())]
        buttons = [i for i in range(js.get_numbuttons()) if js.get_button(i)]
        hats = [js.get_hat(i) for i in range(js.get_numhats())]
        print(f"\rAxes: {axes} | Buttons: {buttons} | Hats: {hats}        ", end="", flush=True)
        time.sleep(0.05)
except KeyboardInterrupt:
    print("\nDone.")
finally:
    pygame.quit()