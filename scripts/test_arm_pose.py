import math
import time
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# MediaPipe Pose indices for BOTH arms
# (Because the webcam is flipped/mirrored, left/right labels are visual)
ARMS = {
    "Arm A": (11, 13, 15, 23),  # shoulder, elbow, wrist, hip
    "Arm B": (12, 14, 16, 24),
}

def angle_3pts(a, b, c):
    """Angle in radians at point b formed by a-b-c."""
    ba = (a.x - b.x, a.y - b.y)
    bc = (c.x - b.x, c.y - b.y)
    dot = ba[0] * bc[0] + ba[1] * bc[1]
    mag = math.hypot(*ba) * math.hypot(*bc) + 1e-6
    return math.acos(max(-1.0, min(1.0, dot / mag)))

pose_detector = vision.PoseLandmarker.create_from_options(
    vision.PoseLandmarkerOptions(
        base_options=python.BaseOptions(model_asset_path="pose_landmarker_lite.task"),
        running_mode=vision.RunningMode.VIDEO,
    )
)
hand_detector = vision.HandLandmarker.create_from_options(
    vision.HandLandmarkerOptions(
        base_options=python.BaseOptions(model_asset_path="hand_landmarker.task"),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=2,  # Track both hands
    )
)

cap = cv2.VideoCapture(0)
start_time = time.time()
print("Dual-arm + Wrist rotation test running. Press [Q] to quit.")

try:
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        ts = int((time.time() - start_time) * 1000)

        pose_res = pose_detector.detect_for_video(mp_img, ts)
        hand_res = hand_detector.detect_for_video(mp_img, ts)

        y_offset = 28

        # 1. Draw and compute BOTH arms (Shoulder & Elbow)
        if pose_res.pose_landmarks:
            p = pose_res.pose_landmarks[0]
            for label, (sh_i, el_i, wr_i, hip_i) in ARMS.items():
                sh, el, wr, hip = p[sh_i], p[el_i], p[wr_i], p[hip_i]
                color = (0, 255, 255) if label == "Arm A" else (0, 255, 128)

                for pt in (sh, el, wr):
                    cv2.circle(frame, (int(pt.x * w), int(pt.y * h)), 6, color, -1)
                cv2.line(frame, (int(sh.x * w), int(sh.y * h)), (int(el.x * w), int(el.y * h)), color, 3)
                cv2.line(frame, (int(el.x * w), int(el.y * h)), (int(wr.x * w), int(wr.y * h)), color, 3)

                sh_deg = math.degrees(angle_3pts(hip, sh, el))
                el_deg = math.degrees(angle_3pts(sh, el, wr))
                cv2.putText(
                    frame,
                    f"{label} | Sh: {sh_deg:.0f} deg  El: {el_deg:.0f} deg",
                    (10, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.58,
                    color,
                    2,
                )
                y_offset += 24

        # 2. Draw and compute BOTH hands (Wrist Flex, Wrist Roll, Gripper)
        if hand_res.hand_landmarks:
            for idx, hl in enumerate(hand_res.hand_landmarks):
                wrist = hl[0]
                index_mcp = hl[5]
                middle_mcp = hl[9]
                pinky_mcp = hl[17]
                thumb = hl[4]

                # 4-finger midpoint vs thumb = Gripper
                fx = sum(hl[i].x for i in (8, 12, 16, 20)) / 4.0
                fy = sum(hl[i].y for i in (8, 12, 16, 20)) / 4.0
                grip_dist = math.hypot(thumb.x - fx, thumb.y - fy)

                # Wrist roll = angle between index knuckle (5) and pinky knuckle (17)
                roll_deg = math.degrees(math.atan2(pinky_mcp.y - index_mcp.y, pinky_mcp.x - index_mcp.x))

                # Wrist flex (pitch) = angle of palm (wrist -> middle MCP)
                flex_deg = math.degrees(math.atan2(middle_mcp.y - wrist.y, middle_mcp.x - wrist.x))

                # Draw gripper pinch line (magenta) & wrist roll line (blue/cyan)
                cv2.line(frame, (int(thumb.x * w), int(thumb.y * h)), (int(fx * w), int(fy * h)), (255, 0, 255), 2)
                cv2.line(
                    frame,
                    (int(index_mcp.x * w), int(index_mcp.y * h)),
                    (int(pinky_mcp.x * w), int(pinky_mcp.y * h)),
                    (255, 180, 0),
                    2,
                )

                cv2.putText(
                    frame,
                    f"Hand {idx+1} | Flex: {flex_deg:.0f} deg  Roll: {roll_deg:.0f} deg  Grip: {grip_dist:.3f}",
                    (10, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (255, 0, 255),
                    2,
                )
                y_offset += 24

        cv2.imshow("SO-101 Dual Arm + Wrist Test", frame)
        if (cv2.waitKey(1) & 0xFF) == ord("q"):
            break
finally:
    cap.release()
    cv2.destroyAllWindows()
    pose_detector.close()
    hand_detector.close()