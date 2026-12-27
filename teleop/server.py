import asyncio
import json
import math
import os
import threading
import time
from typing import Dict, Optional

import cv2
import mediapipe as mp
import pygame
from cyberwave import Cyberwave
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from pydantic import BaseModel

load_dotenv()
ENV_ID = os.getenv("CYBERWAVE_ENVIRONMENT_ID")
TWIN_ID = os.getenv("CYBERWAVE_TWIN_ID")
LOG_FILE = "so101_dataset.jsonl"

# Exact limits from SO-101_universal_schema.json
JOINT_LIMITS = {
    "_1": (-1.91986, 1.91986),
    "_2": (-1.74533, 1.74533),
    "_3": (-1.74533, 1.5708),
    "_4": (-1.65806, 1.65806),
    "_5": (-2.79253, 2.79253),
    "_6": (-0.174533, 0.8),
}

POSE_ARMS = {
    "right": (12, 14, 16, 24),
    "left": (11, 13, 15, 23),
}

DEADZONE = 0.08

def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))

def apply_deadzone(val: float, dz: float = DEADZONE) -> float:
    return 0.0 if abs(val) < dz else val

def map_range(val: float, in_min: float, in_max: float, out_min: float, out_max: float) -> float:
    val = clamp(val, min(in_min, in_max), max(in_min, in_max))
    return out_min + (val - in_min) * (out_max - out_min) / (in_max - in_min)

def angle_3pts(a, b, c) -> float:
    ba = (a.x - b.x, a.y - b.y)
    bc = (c.x - b.x, c.y - b.y)
    dot = ba[0] * bc[0] + ba[1] * bc[1]
    mag = math.hypot(*ba) * math.hypot(*bc) + 1e-6
    return math.acos(clamp(dot / mag, -1.0, 1.0))

class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.input_mode = "gamepad"        # "mediapipe" or "gamepad"
        self.tracker_running = False
        self.active_arm = "right"
        self.sync_enabled = False
        self.recording = False
        self.episode_frames = 0
        self.smoothing_alpha = 0.25
        self.send_hz = 15
        self.gamepad_speed = 1.2           # rad/sec at full stick deflection
        self.gamepad_connected = False
        self.gamepad_name = "None"
        self.gp_state = {
            "axes": [0.0, 0.0, 0.0, 0.0, -1.0, -1.0],
            "buttons": [],
            "hat": [0, 0],
        }
        self.joint_enabled = {k: True for k in JOINT_LIMITS}
        self.joint_invert = {k: False for k in JOINT_LIMITS}
        self.raw_targets = {k: 0.0 for k in JOINT_LIMITS}
        self.smoothed = {k: 0.0 for k in JOINT_LIMITS}
        self.sent_values = {k: 0.0 for k in JOINT_LIMITS}
        self.latest_jpeg: Optional[bytes] = None
        self.connected = False
        self.cw_client: Optional[Cyberwave] = None
        self.twin = None
        self.last_status = "Idle"

state = State()
app = FastAPI()

def connect_cyberwave():
    t0 = time.time()
    cw = Cyberwave()
    cw.affect("simulation", environment_id=ENV_ID)
    twin = cw.twin(twin_id=TWIN_ID)
    joints = twin.get_joints()
    latency_ms = round((time.time() - t0) * 1000, 1)
    with state.lock:
        state.cw_client = cw
        state.twin = twin
        state.connected = True
        state.last_status = f"Connected ({latency_ms} ms)"
    return {"ok": True, "twin_id": twin.uuid, "latency_ms": latency_ms, "joints": joints}

def maybe_send_and_record(payload: Dict[str, float], source: str, now: float, last_send_ref: list):
    with state.lock:
        sync_on = state.sync_enabled
        twin = state.twin
        hz = state.send_hz
        rec_on = state.recording

    if sync_on and twin is not None and payload and (now - last_send_ref[0] >= 1.0 / max(1, hz)):
        try:
            twin.set_joints(payload)
            with state.lock:
                state.sent_values.update(payload)
            last_send_ref[0] = now
            if rec_on:
                with open(LOG_FILE, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"timestamp": now, "source": source, "joints": payload}) + "\n")
                with state.lock:
                    state.episode_frames += 1
        except Exception as e:
            with state.lock:
                state.last_status = f"Send error: {e}"

# --- Gamepad Background Loop (Xbox 360 XInput) ---
def joystick_loop():
    pygame.init()
    pygame.joystick.init()
    js = None
    last_time = time.time()
    last_send = [0.0]

    while True:
        now = time.time()
        dt = min(now - last_time, 0.1)
        last_time = now

        pygame.event.pump()
        if pygame.joystick.get_count() == 0:
            js = None
            with state.lock:
                state.gamepad_connected = False
                state.gamepad_name = "None"
                state.gp_state = {
                    "axes": [0.0, 0.0, 0.0, 0.0, -1.0, -1.0],
                    "buttons": [],
                    "hat": [0, 0],
                }
            time.sleep(0.3)
            continue

        if js is None:
            js = pygame.joystick.Joystick(0)
            with state.lock:
                state.gamepad_connected = True
                state.gamepad_name = js.get_name()

        # Capture raw state for live SVG visualizer
        raw_axes = [round(js.get_axis(i), 2) for i in range(min(6, js.get_numaxes()))]
        raw_btns = [i for i in range(js.get_numbuttons()) if js.get_button(i)]
        raw_hat = list(js.get_hat(0)) if js.get_numhats() > 0 else [0, 0]
        with state.lock:
            state.gp_state = {"axes": raw_axes, "buttons": raw_btns, "hat": raw_hat}

        with state.lock:
            mode = state.input_mode
            speed = state.gamepad_speed
            j_enabled = dict(state.joint_enabled)
            j_invert = dict(state.joint_invert)

        if mode != "gamepad":
            time.sleep(0.03)
            continue

        # Read Xbox 360 axes
        lx = apply_deadzone(js.get_axis(0))
        ly = apply_deadzone(js.get_axis(1))
        rx = apply_deadzone(js.get_axis(2))
        ry = apply_deadzone(js.get_axis(3))
        lt = (js.get_axis(4) + 1.0) / 2.0  # 0.0 released -> 1.0 pressed
        rt = (js.get_axis(5) + 1.0) / 2.0
        hat_y = raw_hat[1]

        # Velocity deltas (rad/sec * dt)
        deltas = {
            "_1": lx * speed * dt,            # Left Stick X -> Pan
            "_2": -ly * speed * dt,           # Left Stick Y -> Shoulder
            "_3": -ry * speed * dt,           # Right Stick Y -> Elbow
            "_4": hat_y * speed * dt,         # D-Pad Up/Down -> Wrist Flex
            "_5": rx * speed * dt,            # Right Stick X -> Wrist Roll
            "_6": (rt - lt) * speed * dt,     # RT opens, LT closes
        }

        payload = {}
        with state.lock:
            for k, (lo, hi) in JOINT_LIMITS.items():
                d = deltas[k]
                if j_invert[k]:
                    d = -d
                val = clamp(state.raw_targets[k] + d, lo, hi)
                state.raw_targets[k] = round(val, 4)
                state.smoothed[k] = round(val, 4)
                if j_enabled[k]:
                    payload[k] = state.smoothed[k]

        maybe_send_and_record(payload, "gamepad", now, last_send)
        time.sleep(0.02)

# --- MediaPipe Background Loop ---
def tracker_loop():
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
            num_hands=1,
        )
    )
    cap = None
    start_time = time.time()
    last_send = [0.0]

    try:
        while True:
            with state.lock:
                running = state.tracker_running and (state.input_mode == "mediapipe")
                arm_side = state.active_arm
                alpha = state.smoothing_alpha
                j_enabled = dict(state.joint_enabled)
                j_invert = dict(state.joint_invert)

            if not running:
                if cap is not None:
                    cap.release()
                    cap = None
                time.sleep(0.05)
                continue

            if cap is None:
                cap = cv2.VideoCapture(0)
                if not cap.isOpened():
                    with state.lock:
                        state.last_status = "Error: Could not open webcam"
                        state.tracker_running = False
                    cap = None
                    continue

            ok, frame = cap.read()
            if not ok:
                time.sleep(0.02)
                continue

            frame = cv2.flip(frame, 1)
            h, w, _ = frame.shape
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            ts = int((time.time() - start_time) * 1000)

            pose_res = pose_detector.detect_for_video(mp_img, ts)
            hand_res = hand_detector.detect_for_video(mp_img, ts)

            with state.lock:
                targets = dict(state.raw_targets)

            sh_i, el_i, wr_i, hip_i = POSE_ARMS[arm_side]
            if pose_res.pose_landmarks:
                p = pose_res.pose_landmarks[0]
                sh, el, wr, hip = p[sh_i], p[el_i], p[wr_i], p[hip_i]
                color = (0, 255, 128) if arm_side == "right" else (255, 220, 0)
                for pt in (sh, el, wr):
                    cv2.circle(frame, (int(pt.x * w), int(pt.y * h)), 6, color, -1)
                cv2.line(frame, (int(sh.x * w), int(sh.y * h)), (int(el.x * w), int(el.y * h)), color, 3)
                cv2.line(frame, (int(el.x * w), int(el.y * h)), (int(wr.x * w), int(wr.y * h)), color, 3)

                targets["_1"] = map_range(el.x - sh.x, -0.35, 0.35, -1.5, 1.5)
                targets["_2"] = map_range(angle_3pts(hip, sh, el), 0.2, 2.4, -1.2, 1.2)
                targets["_3"] = map_range(angle_3pts(sh, el, wr), 0.4, 3.0, -1.4, 1.4)

            if hand_res.hand_landmarks:
                hl = hand_res.hand_landmarks[0]
                wrist, idx_mcp, mid_mcp, pnk_mcp, thumb = hl[0], hl[5], hl[9], hl[17], hl[4]
                fx = sum(hl[i].x for i in (8, 12, 16, 20)) / 4.0
                fy = sum(hl[i].y for i in (8, 12, 16, 20)) / 4.0
                grip_dist = math.hypot(thumb.x - fx, thumb.y - fy)

                targets["_4"] = map_range(math.atan2(mid_mcp.y - wrist.y, mid_mcp.x - wrist.x), -2.5, 0.5, -1.4, 1.4)
                targets["_5"] = map_range(math.atan2(pnk_mcp.y - idx_mcp.y, pnk_mcp.x - idx_mcp.x), -1.5, 1.5, -2.0, 2.0)
                targets["_6"] = map_range(grip_dist, 0.03, 0.22, -0.174533, 0.8)

            payload = {}
            with state.lock:
                for k, (lo, hi) in JOINT_LIMITS.items():
                    val = targets[k]
                    if j_invert[k] and k != "_6":
                        val = -val
                    val = clamp(val, lo, hi)
                    state.raw_targets[k] = round(val, 4)
                    state.smoothed[k] = round(state.smoothed[k] + alpha * (val - state.smoothed[k]), 4)
                    if j_enabled[k]:
                        payload[k] = state.smoothed[k]

            maybe_send_and_record(payload, f"mediapipe_{arm_side}", time.time(), last_send)

            ok_jpg, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if ok_jpg:
                with state.lock:
                    state.latest_jpeg = buf.tobytes()
    finally:
        if cap is not None:
            cap.release()
        pose_detector.close()
        hand_detector.close()

threading.Thread(target=joystick_loop, daemon=True).start()
threading.Thread(target=tracker_loop, daemon=True).start()

class ConfigUpdate(BaseModel):
    input_mode: Optional[str] = None
    tracker_running: Optional[bool] = None
    active_arm: Optional[str] = None
    sync_enabled: Optional[bool] = None
    recording: Optional[bool] = None
    smoothing_alpha: Optional[float] = None
    send_hz: Optional[int] = None
    gamepad_speed: Optional[float] = None
    joint_enabled: Optional[Dict[str, bool]] = None
    joint_invert: Optional[Dict[str, bool]] = None

class ManualJoint(BaseModel):
    joints: Dict[str, float]

@app.get("/")
def serve_ui():
    return FileResponse("index.html")

@app.get("/video_feed")
def video_feed():
    def generate():
        while True:
            with state.lock:
                jpg = state.latest_jpeg
            if jpg is not None:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            time.sleep(0.04)
    return StreamingResponse(generate(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.post("/api/test-connection")
def api_test_connection():
    try:
        return connect_cyberwave()
    except Exception as e:
        with state.lock:
            state.connected = False
            state.last_status = f"Error: {e}"
        return {"ok": False, "error": str(e)}

@app.get("/api/joints")
def api_get_joints():
    with state.lock:
        twin = state.twin
    if twin is None:
        return {"ok": False, "error": "Not connected"}
    return {"ok": True, "joints": twin.get_joints()}

@app.post("/api/joints/set")
def api_set_joints(body: ManualJoint):
    with state.lock:
        twin = state.twin
    if twin is None:
        return {"ok": False, "error": "Not connected"}
    clamped = {k: round(clamp(v, *JOINT_LIMITS[k]), 4) for k, v in body.joints.items() if k in JOINT_LIMITS}
    twin.set_joints(clamped)
    with state.lock:
        state.sent_values.update(clamped)
        state.smoothed.update(clamped)
        state.raw_targets.update(clamped)
    return {"ok": True, "sent": clamped}

@app.post("/api/joints/home")
def api_home():
    return api_set_joints(ManualJoint(joints={k: 0.0 for k in JOINT_LIMITS}))

@app.post("/api/joints/sweep/{joint_name}")
def api_sweep(joint_name: str):
    if joint_name not in JOINT_LIMITS:
        return {"ok": False, "error": "Invalid joint"}
    with state.lock:
        twin = state.twin
    if twin is None:
        return {"ok": False, "error": "Not connected"}
    target = 0.25 if joint_name != "_6" else 0.5
    twin.set_joints({joint_name: target})
    time.sleep(0.7)
    twin.set_joints({joint_name: 0.0})
    return {"ok": True, "swept": joint_name}

@app.post("/api/config")
def api_config(cfg: ConfigUpdate):
    with state.lock:
        if cfg.input_mode in ("mediapipe", "gamepad"):
            state.input_mode = cfg.input_mode
        if cfg.tracker_running is not None:
            state.tracker_running = cfg.tracker_running
        if cfg.active_arm in ("right", "left"):
            state.active_arm = cfg.active_arm
        if cfg.sync_enabled is not None:
            state.sync_enabled = cfg.sync_enabled
        if cfg.recording is not None:
            state.recording = cfg.recording
        if cfg.smoothing_alpha is not None:
            state.smoothing_alpha = clamp(cfg.smoothing_alpha, 0.05, 0.85)
        if cfg.send_hz is not None:
            state.send_hz = int(clamp(cfg.send_hz, 1, 30))
        if cfg.gamepad_speed is not None:
            state.gamepad_speed = clamp(cfg.gamepad_speed, 0.2, 3.0)
        if cfg.joint_enabled:
            state.joint_enabled.update(cfg.joint_enabled)
        if cfg.joint_invert:
            state.joint_invert.update(cfg.joint_invert)
    return {"ok": True}

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            with state.lock:
                snapshot = {
                    "input_mode": state.input_mode,
                    "tracker_running": state.tracker_running,
                    "active_arm": state.active_arm,
                    "sync_enabled": state.sync_enabled,
                    "recording": state.recording,
                    "episode_frames": state.episode_frames,
                    "gamepad_connected": state.gamepad_connected,
                    "gamepad_name": state.gamepad_name,
                    "gp_state": state.gp_state,
                    "connected": state.connected,
                    "status": state.last_status,
                    "raw_targets": state.raw_targets,
                    "smoothed": state.smoothed,
                    "sent_values": state.sent_values,
                    "smoothing_alpha": state.smoothing_alpha,
                    "send_hz": state.send_hz,
                }
            await ws.send_json(snapshot)
            await asyncio.sleep(0.1)
    except WebSocketDisconnect:
        pass