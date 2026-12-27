# import math
# import os
# import time
# import numpy as np
# from dotenv import load_dotenv
# from ikpy.chain import Chain
# from cyberwave import Cyberwave

# # 1. Connect to Cyberwave & attach to running MuJoCo simulation
# load_dotenv()
# cw = Cyberwave(api_key=os.environ["CYBERWAVE_API_KEY"])
# env_id = os.environ["CYBERWAVE_ENVIRONMENT_ID"]
# robot = cw.twin(twin_id=os.environ["CYBERWAVE_TWIN_ID"])

# cw.affect("simulation")
# time.sleep(2.0)  # allow controller policy to finish attaching

# joint_names = robot.joints.list()
# print("Connected! Schema joint names:", joint_names)

# # 2. Load URDF with IKPy 5.0+ syntax
# arm_chain = Chain.from_urdf_file(
#     "so101_new_calib.urdf",
#     active_joints_mask=[0, True, True, True, True, True, 0],
# )

# # 3. Exact base coordinates from get_positions.py, rotated 180° (negated) into URDF frame
# #    arm    = ( 0.000000, -0.121785, 0.000000), rot=(0, 0, 0, 1) -> 180° around Z
# #    vial   = (-0.238197,  0.093141, 0.063000) -> rel=(-0.238197,  0.214926)
# #    tray_b = ( 0.180000,  0.160000, 0.000000) -> rel=( 0.180000,  0.281785)
# ARM_WORLD_XYZ = (0.000000, -0.121785, 0.000000)
# SRC_XY = ( 0.238197, -0.214926)   # Exact 2 mL HPLC vial location (URDF frame)
# DST_XY = (-0.180000, -0.281785)   # Tray B center (URDF frame)

# # Fine-tuning offsets in URDF frame (dx, dy, dz) in meters.
# # Adjust these after checking the printed FK pose vs. vial world position.
# PICK_OFFSET_XYZ = (0.0, 0.0, 0.0)
# DROP_OFFSET_XYZ = (0.0, 0.0, 0.0)

# # Vial base is at z=0.063, cap center is ~0.028 above base -> z=0.091
# Z_HOVER = 0.140
# Z_GRASP = 0.091
# Z_DROP  = 0.095

# GRIP_OPEN  = 0.75   # ~43.0° wide open
# GRIP_CLOSE = 0.08   # tightened slightly to pinch the 10 mm cap firmly

# WRIST_ROLL_RAD = math.pi / 2  # keeps camera above the wrist and jaws horizontal
# HOME_Q6 = [0.0, 0.0, 0.0, 0.0, 0.0, GRIP_OPEN]

# TRACKED_ASSETS = [
#     ("arm",    "SO-101 Vial Inspection Arm"),
#     ("vial",   "2 mL HPLC autosampler vial"),
#     ("tray_a", "50-well vial rack — simplified review model"),
#     ("tray_b", "Tray B (Destination)"),
# ]

# def apply_offset(xy, z, offset):
#     return [xy[0] + offset[0], xy[1] + offset[1], z + offset[2]]

# WAYPOINTS = [
#     ("HOME_START",    "HOME",                                       GRIP_OPEN),
#     ("PICK_APPROACH", apply_offset(SRC_XY, Z_HOVER, PICK_OFFSET_XYZ), GRIP_OPEN),
#     ("PICK_LOWER",    apply_offset(SRC_XY, Z_GRASP, PICK_OFFSET_XYZ), GRIP_OPEN),
#     ("PICK_CLOSE",    None,                                         GRIP_CLOSE),
#     ("PICK_LIFT",     apply_offset(SRC_XY, Z_HOVER, PICK_OFFSET_XYZ), GRIP_CLOSE),
#     ("TRANSIT_DST",   apply_offset(DST_XY, Z_HOVER, DROP_OFFSET_XYZ), GRIP_CLOSE),
#     ("PLACE_LOWER",   apply_offset(DST_XY, Z_DROP,  DROP_OFFSET_XYZ), GRIP_CLOSE),
#     ("PLACE_OPEN",    None,                                         GRIP_OPEN),
#     ("RETRACT",       apply_offset(DST_XY, Z_HOVER, DROP_OFFSET_XYZ), GRIP_OPEN),
#     ("HOME_END",      "HOME",                                       GRIP_OPEN),
# ]

# def solve_ik(xyz, seed=None):
#     base_seed = np.zeros(len(arm_chain.joints)) if seed is None else seed
#     ik_full = arm_chain.inverse_kinematics(
#         target_position=xyz,
#         target_orientation=[0, 0, -1],
#         orientation_mode="Z",
#         initial_position={"points": [base_seed], "n": 15, "seed": 0},
#     )
#     q5 = ik_full[1:6].tolist()
#     q5[4] = WRIST_ROLL_RAD
#     return q5, ik_full

# def fk_world_xyz(q5):
#     """Compute end-effector (x, y, z) from forward kinematics in both URDF and world frames."""
#     full_q = np.zeros(len(arm_chain.joints))
#     full_q[1:6] = q5
#     tf = arm_chain.forward_kinematics(full_q)
#     lx, ly, lz = tf[:3, 3]
#     # Invert 180° Z rotation + add arm base position to get Cyberwave world coordinates
#     wx = -lx + ARM_WORLD_XYZ[0]
#     wy = -ly + ARM_WORLD_XYZ[1]
#     wz =  lz + ARM_WORLD_XYZ[2]
#     return (lx, ly, lz), (wx, wy, wz)

# def print_scene_snapshot(live_q6):
#     q5 = live_q6[:5]
#     (lx, ly, lz), (wx, wy, wz) = fk_world_xyz(q5)
#     print("  [Arm live joints rad]:", [round(v, 3) for v in live_q6])
#     print("  [Arm live joints deg]:", [round(math.degrees(v), 1) for v in live_q6])
#     print(f"  [Arm FK URDF  xyz]   : ({lx:.4f}, {ly:.4f}, {lz:.4f})")
#     print(f"  [Arm FK World xyz]   : ({wx:.4f}, {wy:.4f}, {wz:.4f})")

#     try:
#         twins = {t.name: t for t in cw.twins.list(environment_id=env_id)}
#         print("  [Scene asset positions (world xyz)]:")
#         for label, name in TRACKED_ASSETS:
#             if name in twins:
#                 t = twins[name]
#                 print(f"    {label:6s}: ({t.position_x:.4f}, {t.position_y:.4f}, {t.position_z:.4f})")
#             else:
#                 print(f"    {label:6s}: (not found)")
#     except Exception as e:
#         print(f"  [Scene asset lookup failed]: {e}")

# def send_joints(q6):
#     for name, angle in zip(joint_names, q6):
#         robot.joints.set(name, float(angle))

# def move_smooth(curr_q, targ_q, duration=3.0, steps=30):
#     c, t = np.array(curr_q, float), np.array(targ_q, float)
#     dt = duration / steps  # ~10 Hz command rate to reduce MuJoCo jitter
#     for i in range(1, steps + 1):
#         alpha = 0.5 * (1.0 - np.cos(np.pi * (i / steps)))  # cosine ease-in-out
#         send_joints((c + alpha * (t - c)).tolist())
#         time.sleep(dt)
#     return t.tolist()

# def main():
#     live = robot.joints.get()
#     curr_q = [float(live.get(name, 0.0)) for name in joint_names]
#     last_q5 = curr_q[:5]
#     ik_seed = None

#     try:
#         idx = 0
#         while idx < len(WAYPOINTS):
#             name, xyz, grip = WAYPOINTS[idx]

#             if xyz == "HOME":
#                 target_q6 = HOME_Q6[:]
#                 last_q5 = HOME_Q6[:5]
#                 ik_seed = None
#             elif xyz is None:
#                 target_q6 = last_q5 + [grip]
#             else:
#                 if name == "TRANSIT_DST":
#                     ik_seed = None
#                 q5, ik_seed = solve_ik(xyz, seed=ik_seed)
#                 last_q5 = q5
#                 target_q6 = q5 + [grip]

#             print(
#                 f"\n==> [{idx + 1}/{len(WAYPOINTS)}] {name} | "
#                 f"target_urdf={xyz if not isinstance(xyz, list) else [round(v, 3) for v in xyz]} | "
#                 f"cmd_q={[round(a, 3) for a in target_q6]}"
#             )
#             curr_q = move_smooth(curr_q, target_q6, duration=3.0, steps=30)
#             time.sleep(0.3)

#             live_after = robot.joints.get()
#             live_q6 = [float(live_after.get(n, 0.0)) for n in joint_names]
#             print_scene_snapshot(live_q6)

#             choice = input(
#                 "Screenshot this pose if needed. "
#                 "[Enter = next | p = previous | r = repeat | q = quit]: "
#             ).strip().lower()

#             if choice == "q":
#                 print("Aborted by user.")
#                 break
#             elif choice == "r":
#                 continue
#             elif choice == "p":
#                 idx = max(0, idx - 1)
#                 continue
#             else:
#                 idx += 1
#     finally:
#         cw.disconnect()
#         print("\nDone & disconnected.")

# if __name__ == "__main__":
#     main()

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
env_id = os.environ["CYBERWAVE_ENVIRONMENT_ID"]
robot = cw.twin(twin_id=os.environ["CYBERWAVE_TWIN_ID"])

cw.affect("simulation")
time.sleep(2.0)  # allow controller policy to finish attaching

joint_names = robot.joints.list()
print("Connected! Schema joint names:", joint_names)

# 2. Load URDF with IKPy 5.0+ syntax (all 5 arm joints active so IK converges cleanly)
WRIST_ROLL_RAD = math.pi / 2  # keeps camera above the wrist and jaws horizontal

arm_chain = Chain.from_urdf_file(
    "so101_new_calib.urdf",
    active_joints_mask=[0, True, True, True, True, True, 0],
)

# 3. Exact base coordinates from get_positions.py, rotated 180° (negated) into URDF frame
ARM_WORLD_XYZ = (0.000000, -0.121785, 0.000000)
SRC_XY = ( 0.238197, -0.214926)   # Exact 2 mL HPLC vial location (URDF frame)
DST_XY = (-0.180000, -0.281785)   # Tray B center (URDF frame)

# Compensation measured from previous clean run's FK printout (target - actual)
PICK_OFFSET_XYZ = (-0.0238, -0.0326, 0.0394)
DROP_OFFSET_XYZ = (-0.0339,  0.0219, 0.0400)

# Vial base is at z=0.063, cap center is ~0.028 above base -> z=0.091
Z_HOVER = 0.140
Z_GRASP = 0.091
Z_DROP  = 0.095

GRIP_OPEN  = 0.75   # ~43.0° wide open
GRIP_CLOSE = 0.08   # tightened slightly to pinch the 10 mm cap firmly

HOME_Q6 = [0.0, 0.0, 0.0, 0.0, 0.0, GRIP_OPEN]

TRACKED_ASSETS = [
    ("arm",    "SO-101 Vial Inspection Arm"),
    ("vial",   "2 mL HPLC autosampler vial"),
    ("tray_a", "50-well vial rack — simplified review model"),
    ("tray_b", "Tray B (Destination)"),
]

def apply_offset(xy, z, offset):
    return [xy[0] + offset[0], xy[1] + offset[1], z + offset[2]]

WAYPOINTS = [
    ("HOME_START",    "HOME",                                         GRIP_OPEN),
    ("PICK_APPROACH", apply_offset(SRC_XY, Z_HOVER, PICK_OFFSET_XYZ), GRIP_OPEN),
    ("PICK_LOWER",    apply_offset(SRC_XY, Z_GRASP, PICK_OFFSET_XYZ), GRIP_OPEN),
    ("PICK_CLOSE",    None,                                           GRIP_CLOSE),
    ("PICK_LIFT",     apply_offset(SRC_XY, Z_HOVER, PICK_OFFSET_XYZ), GRIP_CLOSE),
    ("TRANSIT_DST",   apply_offset(DST_XY, Z_HOVER, DROP_OFFSET_XYZ), GRIP_CLOSE),
    ("PLACE_LOWER",   apply_offset(DST_XY, Z_DROP,  DROP_OFFSET_XYZ), GRIP_CLOSE),
    ("PLACE_OPEN",    None,                                           GRIP_OPEN),
    ("RETRACT",       apply_offset(DST_XY, Z_HOVER, DROP_OFFSET_XYZ), GRIP_OPEN),
    ("HOME_END",      "HOME",                                         GRIP_OPEN),
]

def solve_ik(xyz, seed=None):
    base_seed = np.zeros(len(arm_chain.joints)) if seed is None else seed
    ik_full = arm_chain.inverse_kinematics(
        target_position=xyz,
        target_orientation=[0, 0, -1],
        orientation_mode="Z",
        initial_position={"points": [base_seed], "n": 15, "seed": 0},
    )
    q5 = ik_full[1:6].tolist()
    q5[4] = WRIST_ROLL_RAD  # keep camera on top & jaws horizontal (compensated by offsets above)
    return q5, ik_full

def fk_world_xyz(q5):
    """Compute end-effector (x, y, z) from forward kinematics in both URDF and world frames."""
    full_q = np.zeros(len(arm_chain.joints))
    full_q[1:6] = q5
    tf = arm_chain.forward_kinematics(full_q)
    lx, ly, lz = tf[:3, 3]
    wx = -lx + ARM_WORLD_XYZ[0]
    wy = -ly + ARM_WORLD_XYZ[1]
    wz =  lz + ARM_WORLD_XYZ[2]
    return (lx, ly, lz), (wx, wy, wz)

def print_scene_snapshot(live_q6):
    q5 = live_q6[:5]
    (lx, ly, lz), (wx, wy, wz) = fk_world_xyz(q5)
    print("  [Arm live joints rad]:", [round(v, 3) for v in live_q6])
    print("  [Arm live joints deg]:", [round(math.degrees(v), 1) for v in live_q6])
    print(f"  [Arm FK URDF  xyz]   : ({lx:.4f}, {ly:.4f}, {lz:.4f})")
    print(f"  [Arm FK World xyz]   : ({wx:.4f}, {wy:.4f}, {wz:.4f})")

    try:
        twins = {t.name: t for t in cw.twins.list(environment_id=env_id)}
        print("  [Scene asset positions (world xyz)]:")
        for label, name in TRACKED_ASSETS:
            if name in twins:
                t = twins[name]
                print(f"    {label:6s}: ({t.position_x:.4f}, {t.position_y:.4f}, {t.position_z:.4f})")
            else:
                print(f"    {label:6s}: (not found)")
    except Exception as e:
        print(f"  [Scene asset lookup failed]: {e}")

def send_joints(q6):
    for name, angle in zip(joint_names, q6):
        robot.joints.set(name, float(angle))

def move_smooth(curr_q, targ_q, duration=3.0, steps=30):
    c, t = np.array(curr_q, float), np.array(targ_q, float)
    dt = duration / steps  # ~10 Hz command rate to reduce MuJoCo jitter
    for i in range(1, steps + 1):
        alpha = 0.5 * (1.0 - np.cos(np.pi * (i / steps)))  # cosine ease-in-out
        send_joints((c + alpha * (t - c)).tolist())
        time.sleep(dt)
    return t.tolist()

def main():
    live = robot.joints.get()
    curr_q = [float(live.get(name, 0.0)) for name in joint_names]
    last_q5 = curr_q[:5]
    ik_seed = None

    try:
        idx = 0
        while idx < len(WAYPOINTS):
            name, xyz, grip = WAYPOINTS[idx]

            if xyz == "HOME":
                target_q6 = HOME_Q6[:]
                last_q5 = HOME_Q6[:5]
                ik_seed = None
            elif xyz is None:
                # Hold exact arm joints while only opening/closing the gripper
                target_q6 = last_q5 + [grip]
            else:
                if name == "TRANSIT_DST":
                    ik_seed = None
                q5, ik_seed = solve_ik(xyz, seed=ik_seed)
                last_q5 = q5
                target_q6 = q5 + [grip]

            print(
                f"\n==> [{idx + 1}/{len(WAYPOINTS)}] {name} | "
                f"target_urdf={xyz if not isinstance(xyz, list) else [round(v, 3) for v in xyz]} | "
                f"cmd_q={[round(a, 3) for a in target_q6]}"
            )
            curr_q = move_smooth(curr_q, target_q6, duration=3.0, steps=30)
            time.sleep(0.3)

            live_after = robot.joints.get()
            live_q6 = [float(live_after.get(n, 0.0)) for n in joint_names]
            print_scene_snapshot(live_q6)

            choice = input(
                "Screenshot this pose if needed. "
                "[Enter = next | p = previous | r = repeat | q = quit]: "
            ).strip().lower()

            if choice == "q":
                print("Aborted by user.")
                break
            elif choice == "r":
                continue
            elif choice == "p":
                idx = max(0, idx - 1)
                continue
            else:
                idx += 1
    finally:
        cw.disconnect()
        print("\nDone & disconnected.")

if __name__ == "__main__":
    main()