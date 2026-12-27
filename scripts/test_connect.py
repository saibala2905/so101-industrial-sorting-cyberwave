import os
import time
from dotenv import load_dotenv
from cyberwave import Cyberwave

load_dotenv()

env_id = os.getenv("CYBERWAVE_ENVIRONMENT_ID")
twin_id = os.getenv("CYBERWAVE_TWIN_ID")

cw = Cyberwave()
cw.affect("simulation", environment_id=env_id)

# Grab the interactive Twin object by UUID (instead of TwinSchema from .list())
arm = cw.twin(twin_id=twin_id)
print("Loaded twin object:", type(arm), "| UUID:", arm.uuid)

# Inspect joint-related methods on this SDK version
joint_methods = [m for m in dir(arm) if "joint" in m.lower() or "state" in m.lower() or "move" in m.lower()]
print("Available joint/move methods:", joint_methods)

# Try reading current joints
if hasattr(arm, "get_joints"):
    joints = arm.get_joints()
    print("Current joints:", joints)
    if joints and hasattr(arm, "set_joints"):
        first_joint = list(joints.keys())[0]
        print(f"Moving {first_joint} to -0.2 rad...")
        arm.set_joints({first_joint: -0.2})
        time.sleep(1.5)
        print("Returning to 0.0 rad...")
        arm.set_joints({first_joint: 0.0})
elif hasattr(arm, "joints"):
    print("arm.joints:", arm.joints)