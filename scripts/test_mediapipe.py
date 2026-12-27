import math
import time
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),         # Thumb
    (0, 5), (5, 6), (6, 7), (7, 8),         # Index
    (5, 9), (9, 10), (10, 11), (11, 12),    # Middle
    (9, 13), (13, 14), (14, 15), (15, 16),  # Ring
    (13, 17), (17, 18), (18, 19), (19, 20), # Pinky
    (0, 17),                                # Palm base
]

base_options = python.BaseOptions(model_asset_path="hand_landmarker.task")
options = vision.HandLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_hands=1,
    min_hand_detection_confidence=0.7,
    min_tracking_confidence=0.6,
)

detector = vision.HandLandmarker.create_from_options(options)
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    raise RuntimeError("Could not open webcam (index 0).")

print("MediaPipe Tasks test running. Press [Q] to quit.")
start_time = time.time()

try:
    while True:
        ok, frame = cap.read()
        if not ok:
            break

        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp_ms = int((time.time() - start_time) * 1000)

        result = detector.detect_for_video(mp_image, timestamp_ms)

        if result.hand_landmarks:
            lm = result.hand_landmarks[0]

            for a, b in HAND_CONNECTIONS:
                pt1 = (int(lm[a].x * w), int(lm[a].y * h))
                pt2 = (int(lm[b].x * w), int(lm[b].y * h))
                cv2.line(frame, pt1, pt2, (255, 255, 255), 2)
            for p in lm:
                cv2.circle(frame, (int(p.x * w), int(p.y * h)), 4, (0, 255, 0), -1)

            wrist = lm[0]
            thumb_tip = lm[4]
            index_tip = lm[8]
            pinch = math.hypot(thumb_tip.x - index_tip.x, thumb_tip.y - index_tip.y)

            cv2.putText(frame, f"Wrist X: {wrist.x:.2f}  Y: {wrist.y:.2f}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.putText(frame, f"Pinch: {pinch:.3f}", (10, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        else:
            cv2.putText(frame, "No hand detected", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        cv2.imshow("MediaPipe Hand Test", frame)
        if (cv2.waitKey(1) & 0xFF) == ord("q"):
            break
finally:
    cap.release()
    cv2.destroyAllWindows()
    detector.close()