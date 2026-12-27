import math
import os
import time
import numpy as np
from dotenv import load_dotenv
from ikpy.chain import Chain
from cyberwave import Cyberwave

# 1. Connect to Cyberwave & attach to running MuJoCo simulation
load_dotenv()
cw = Cyberwave(api_key=os.environ["CYBERWAVE_API_KEY"])
robot = cw.twin(twin_id=os.environ["CYBERWAVE_TWIN_ID"])

cw.affect("simulation")
time.sleep(2.0)

joint_names = robot.joints.list()
print("Connected! Joints:", joint_names)

# 2. Load URDF for FK readout only (we are jogging joints directly)
arm_chain = Chain.from_urdf_file(
    "so101_new_calib.urdf",
    active_joints_mask=[0, True, True, True, True, True, 0],
)

ARM_WORLD_XYZ = (0.000000, -0.121785, 0.000000)
VIAL_WORLD_XYZ = (-0.238197, 0.093141, 0.091000)  # cap center at ~z=0.091

# Starting at your exact last pose
START_Q6 = [-0.858, 0.846, 0.774, -1.45, 1.571, -0.07]
GRIP_OPEN = 0.75
GRIP_CLOSE = -0.12  # tighter pinch on the blue-teal cap
STEP_RAD = 0.01     # ~0.57° per tap for fine alignment

def fk_world_xyz(q5):
    full_q = np.zeros(len(arm_chain.joints))
    full_q[1:6] = q5
    tf = arm_chain.forward_kinematics(full_q)
    lx, ly, lz = tf[:3, 3]
    wx = -lx + ARM_WORLD_XYZ[0]
    wy = -ly + ARM_WORLD_XYZ[1]
    wz =  lz + ARM_WORLD_XYZ[2]
    return (lx, ly, lz), (wx, wy, wz)

def send_joints(q6):
    for name, angle in zip(joint_names, q6):
        robot.joints.set(name, float(angle))

def move_smooth(curr_q, targ_q, duration=1.2, steps=12):
    c, t = np.array(curr_q, float), np.array(targ_q, float)
    dt = duration / steps
    for i in range(1, steps + 1):
        alpha = 0.5 * (1.0 - np.cos(np.pi * (i / steps)))
        send_joints((c + alpha * (t - c)).tolist())
        time.sleep(dt)
    return t.tolist()

def print_status(q6):
    (lx, ly, lz), (wx, wy, wz) = fk_world_xyz(q6[:5])
    print("\n--- Current Pose ---")
    print("  rad  :", [round(v, 4) for v in q6])
    print("  deg  :", [round(math.degrees(v), 1) for v in q6])
    print(f"  FK URDF  xyz : ({lx:.4f}, {ly:.4f}, {lz:.4f})")
    print(f"  FK World xyz : ({wx:.4f}, {wy:.4f}, {wz:.4f})")
    print(
        f"  Delta to vial cap (world): "
        f"dx={VIAL_WORLD_XYZ[0]-wx:+.4f}, dy={VIAL_WORLD_XYZ[1]-wy:+.4f}, dz={VIAL_WORLD_XYZ[2]-wz:+.4f}"
    )

def main():
    global STEP_RAD
    live = robot.joints.get()
    curr_q = [float(live.get(n, 0.0)) for n in joint_names]

    print("\nMoving smoothly to START_Q6...")
    curr_q = move_smooth(curr_q, START_Q6, duration=2.5, steps=25)
    print_status(curr_q)

    print(f"""
Commands:
  1+ / 1-   Base yaw (_1)
  2+ / 2-   Shoulder (_2)
  3+ / 3-   Elbow (_3)
  4+ / 4-   Wrist pitch (_4)
  5+ / 5-   Wrist roll (_5)
  6+ / 6-   Gripper (_6: open={GRIP_OPEN}, close={GRIP_CLOSE})
  open      Set gripper to {GRIP_OPEN}
  close     Set gripper to {GRIP_CLOSE}
  step X    Set nudge size in radians (e.g. 'step 0.01' or 'step 0.03')
  s         Print copy-pasteable GRASP_Q6 for poc_03_cyberwave_run.py
  q         Quit
""")

    try:
        while True:
            cmd = input(f"[step={STEP_RAD:.3f} rad] > ").strip().lower()
            if not cmd:
                continue
            if cmd == "q":
                break
            elif cmd.startswith("step "):
                try:
                    STEP_RAD = float(cmd.split()[1])
                    print(f"Step size set to {STEP_RAD:.4f} rad ({math.degrees(STEP_RAD):.2f}°)")
                except ValueError:
                    print("Usage: step 0.01")
                continue
            elif cmd == "open":
                targ = curr_q[:]
                targ[5] = GRIP_OPEN
                curr_q = move_smooth(curr_q, targ, duration=0.8, steps=8)
                print_status(curr_q)
                continue
            elif cmd == "close":
                targ = curr_q[:]
                targ[5] = GRIP_CLOSE
                curr_q = move_smooth(curr_q, targ, duration=0.8, steps=8)
                print_status(curr_q)
                continue
            elif cmd == "s":
                print("\n=== COPY THIS INTO poc_03_cyberwave_run.py ===")
                print(f"GRASP_Q6 = {[round(v, 4) for v in curr_q]}")
                (lx, ly, lz), _ = fk_world_xyz(curr_q[:5])
                print(f"FK URDF xyz at contact: ({lx:.4f}, {ly:.4f}, {lz:.4f})")
                print("==============================================\n")
                continue

            if len(cmd) == 2 and cmd[0] in "123456" and cmd[1] in "+-":
                idx = int(cmd[0]) - 1
                sign = 1.0 if cmd[1] == "+" else -1.0
                targ = curr_q[:]
                targ[idx] += sign * STEP_RAD
                curr_q = move_smooth(curr_q, targ, duration=0.6, steps=6)
                print_status(curr_q)
            else:
                print("Unknown command. Try 1+, 2-, open, close, step 0.01, s, or q.")
    finally:
        cw.disconnect()
        print("Disconnected.")

if __name__ == "__main__":
    main()