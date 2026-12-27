import os
from dotenv import load_dotenv
from cyberwave import Cyberwave

load_dotenv()
cw = Cyberwave(api_key=os.environ["CYBERWAVE_API_KEY"])
env_id = os.environ["CYBERWAVE_ENVIRONMENT_ID"]

twins = {t.name: t for t in cw.twins.list(environment_id=env_id)}

targets = [
    ("arm",    "SO-101 Vial Inspection Arm"),
    ("vial",   "2 mL HPLC autosampler vial"),
    ("tray_a", "50-well vial rack — simplified review model"),
    ("tray_b", "Tray B (Destination)"),
]

coords = {}
for label, name in targets:
    t = twins[name]
    coords[label] = (t.position_x, t.position_y, t.position_z)
    print(
        f"{label:6s} | pos=({t.position_x:.6f}, {t.position_y:.6f}, {t.position_z:.6f}) "
        f"| rot=({t.rotation_w:.3f}, {t.rotation_x:.3f}, {t.rotation_y:.3f}, {t.rotation_z:.3f})"
    )

ax, ay, az = coords["arm"]
vx, vy, vz = coords["vial"]
bx, by, bz = coords["tray_b"]

print("\n--- Relative to SO-101 arm base ---")
print(f"vial - arm   : ({vx - ax:.6f}, {vy - ay:.6f}, {vz - az:.6f})")
print(f"tray_b - arm : ({bx - ax:.6f}, {by - ay:.6f}, {bz - az:.6f})")
print(f"vial cap z (relative to arm base): {(vz + 0.028) - az:.6f}")