# SO-101 Industrial Quality Inspection & Color Sorting Workstation

An end-to-end **Physical AI & Robotics** simulation project built in **Cyberwave (MuJoCo)** featuring a 6-DOF **SO-101** robotic arm. It combines:
1. A custom **FastAPI + HTML Teleop Cockpit** (`so101-hand-teleop`) supporting **Gamepad** and **MediaPipe** hand/pose tracking.
2. An **Industrial Quality Inspection & Sorting Cell** with dual cameras and a 3-tier Andon status tower lamp.
3. **Autonomous VLM Sorting Workflows** powered by **Gemini 3.8 Flash** to inspect parts and sort them into **PASS (Green)** or **FAIL (Red)** bins.

---

## System Architecture

![SO-101 Full-Stack Robotics Architecture](./docs/architecture_diagram.png)

---

## Demo Recordings

### PASS Scenario — Blue Cube → Green Bin

| Overhead Camera (`logitech_cam_inspect_pass.mp4`) | Wrist Camera (`wrist_cam_inspect_pass.mp4`) |
| :---: | :---: |
| <video src="./Recordings/logitech_cam_inspect_pass.mp4" controls width="100%"></video> | <video src="./Recordings/wrist_cam_inspect_pass.mp4" controls width="100%"></video> |

### REJECT Scenario — Yellow / Non-Blue Cube → Red Bin

| Overhead Camera (`logitech_cam_inspect_reject.mp4`) | Wrist Camera (`wrist_cam_inspect_reject.mp4`) |
| :---: | :---: |
| <video src="./Recordings/logitech_cam_inspect_reject.mp4" controls width="100%"></video> | <video src="./Recordings/wrist_cam_inspect_reject.mp4" controls width="100%"></video> |

> *Note: If a browser blocks inline `<video>` playback from relative paths on GitHub, click any file directly in the [`Recordings/`](./Recordings) folder to stream or download it.*

---

## Workstation Overview

| Front View | Lateral / 3/4 View |
| :---: | :---: |
| ![Industrial Inspection Workbench](./docs/industrial_inspection_workbench.png) | ![Workbench Lateral View](./docs/workbench_lateral_view.png) |

### Simulation Setup (`environment_file_export/`)
Built in **Cyberwave MuJoCo** (`6 twins`, `21 primitives`) with full scene exports included in `environment_file_export/` (`mujoco.zip`, `mujoco_sense.zip`, and the exported environment JSON/ZIP).

* **Robot:** 6-DOF **SO-101** robotic arm (`so101_new_calib.urdf`)
* **Intake Area:** Yellow-bordered inspection mat with a 35 × 35 × 35 mm cube (~40 g)
* **Sorting Bins:** Green **PASS** bin (right), Red **FAIL** bin (left), and a cardboard shipping box (far right)
* **Status Indicator:** 3-tier tabletop **Andon status tower lamp** (Green / Amber / Red)
* **Cameras:**
  * Overhead RGB inspection camera (`logitech_cam`)
  * Wrist-mounted monocular RGB camera (`wrist_cam` / `observation.images.wrist`)

---

## Autonomous Inspection Workflow

![Cyberwave Inspection Workflow](./docs/workflow.png)

The decision logic is implemented in Cyberwave Workflows (`workflows/wf_4f7f1740dc76.py`) using **Gemini 3.8 Flash**:

1. **`Inspection` (Orchestrator)**
   * `Send Pose` → Moves the SO-101 to an elevated inspection pose above the yellow-bordered mat.
   * `Timer` → Waits for the arm to settle.
   * `Data Source` → Captures `image_bytes` from the wrist camera.
   * `Caption / describe` (**Gemini 3.8 Flash**) → Describes the part on the mat.
   * `Free prompt` (**Gemini 3.8 Flash**) → Evaluates the color rule (`Blue -> True`, `Yellow -> False`).
   * `Conditional` → Branches to the matching sorting workflow (`Run Workflow`).
2. **`Industrial Sorting Green Box`** — Pick and place routine for accepted (blue) parts.
3. **`Industrial Sorting Red Box`** — Pick and place routine for rejected (yellow/non-blue) parts.
4. **`Industrial Sorting Cube Pick`** — Helper pick sequence.

---

## Custom Teleop Cockpit (`teleop/`)

Before automating the sorting cell, I built a local **FastAPI + HTML** teleoperation cockpit (`teleop/server.py` + `teleop/index.html`) for direct human-in-the-loop control and debugging of the SO-101 joints (`_1`–`_6`).

| Gamepad Mode (`teleop_cockpit.png`) | MediaPipe Mode (`hand_gesture_teleop.png`) |
| :---: | :---: |
| ![SO-101 Teleop Cockpit - Gamepad Mode](./docs/teleop_cockpit.png) | ![SO-101 Teleop Cockpit - MediaPipe Mode](./docs/hand_gesture_teleop.png) |

### Features
* **Gamepad Mode:** Cosmic Byte / Xbox 360 mapping (`Left Stick` → `_1 Pan` / `_2 Shoulder`, `Right Stick` → `_3 Elbow` / `_5 Wrist Roll`, `D-Pad` → `_4 Wrist Flex`, `LT/RT` → `_6 Gripper`).
* **MediaPipe Mode:** Live webcam tracking via `hand_landmark.task` and `pose_landmark_lite.task` to mirror arm movement onto the SO-101.
* **Safety & Control Panel:** `DRY RUN` toggle, per-joint inversion (`Inv`), live `Target` vs. `Sent` radian values, smoothing (`Alpha`), send rate (`Hz`), `Read Joints`, `Go Home (0.0)`, per-joint `Test` buttons, and **`PAUSE [Space]`**.

---

## Setup & Installation

### Prerequisites
* **Python 3.10+** (tested on Windows)
* A **Cyberwave** account and workspace with an SO-101 MuJoCo simulation environment
* *(Optional)* A **Cosmic Byte / Xbox 360** gamepad for Gamepad Mode
* *(Optional)* A **webcam** for MediaPipe hand/pose tracking mode

### 1. Clone the Repository
```bash
git clone [https://github.com/saibala2905/so101-hand-teleop.git](https://github.com/saibala2905/so101-hand-teleop.git)
cd so101-hand-teleop