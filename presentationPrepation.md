# MineGuard AI — Complete Presentation Preparation Guide

> **Who this guide is for:** You are presenting tomorrow and starting from zero. Read this from top to bottom once (~15 minutes), skim the diagrams, and practice the **Live Demo Script** once. You'll sound like you built every line yourself!

---

## 1. The 30-Second Elevator Pitch (Memorize This!)

> **"MineGuard AI is a real-time mining vehicle safety and collision-warning system that turns an ordinary camera into an intelligent 3D safety sensor. Even in dense fog, dust, or night conditions, it clears visibility, detects and tracks vehicles using YOLOv8 and ByteTrack, estimates 3D distance using Depth Anything V2 on GPU, visualizes obstacles in a top-down 3D Bird's-Eye View, gives directional lane-aware collision warnings with Time-To-Collision (TTC), and automatically records critical incidents with snapshots and telemetry — all running live on a single RTX 3050 laptop GPU."**

---

## 2. The Problem & Our Solution

```mermaid
flowchart LR
    subgraph P["The Problem in Mines"]
        P1["Blind spots & thick fog/dust/night"]
        P2["Expensive LiDAR & stereo rigs break from vibration"]
        P3["False alarms cause driver alarm fatigue"]
        P4["No automatic evidence after near-misses"]
    end

    subgraph S["MineGuard AI Solution"]
        S1["Adaptive fog dehazing + night enhancement"]
        S2["Single camera + AI depth (Depth Anything V2)"]
        S3["Lane-aware 4-tier rules + TTC warnings"]
        S4["Automatic Black-Box Incident Recorder"]
    end

    P1 --> S1
    P2 --> S2
    P3 --> S3
    P4 --> S4
```

**Why this matters:** Heavy mining haul trucks have massive blind spots, operate in dust/fog/night, and stop slowly. Buying LiDAR for every truck is expensive and fragile. MineGuard AI solves this in **software** using standard cameras.

---

## 3. Complete System Architecture (The Big Picture)

```mermaid
flowchart TD
    IN["Video Source / Camera Stream<br/>(video_fog.mp4, real scenarios, or custom upload)"] --> RESIZE["Resize Work Frame<br/>(Preserve Aspect Ratio)"]

    RESIZE --> ENV["Step 1: Environmental Assessment<br/>(Fog Condition & Night Brightness)"]

    ENV --> DISP{"Step 2: Selective Enhancement<br/>Dispatcher"}
    DISP -->|Clear Day| BYP["CLEAR_BYPASS<br/>(Raw Frame)"]
    DISP -->|Light / Medium / Dense Fog| FOG["FOG_ADAPTIVE<br/>(Fast LAB CLAHE, clipLimit=3.0)"]
    DISP -->|Dense Fog w/ DCP| DCP["DCP_V5_FOG<br/>(Dark Channel Prior)"]
    DISP -->|Night / Dark| NIGHT["NIGHT_CLAHE<br/>(Low-light CLAHE)"]

    BYP --> DET["Step 3: YOLOv8n Detector<br/>(Finds cars, trucks, buses, etc. on GPU)"]
    FOG --> DET
    DCP --> DET
    NIGHT --> DET

    DET --> TRK["Step 4: ByteTrack Tracker<br/>(Assigns persistent IDs across frames)"]

    RESIZE --> DEPTH["Step 5: Depth Anything V2 Small<br/>(FP16 on CUDA, cached every 3 frames)"]

    RESIZE --> CORR["Step 5b: Corridor Failsafe<br/>(Bright Headlights + Fog Silhouettes)"]

    TRK --> FUSE["Step 6: Safety & Risk Engine<br/>(Fused Distance, Speed, TTC, 4-Tier Lane Rules)"]
    DEPTH --> FUSE
    CORR --> FUSE

    FUSE --> BEV["Step 7: 3D Bird's-Eye View (BEV)<br/>(Top-down Point-Cloud Projection)"]
    FUSE --> BANNER["Road Clearance Banner<br/>(CLEAR / WARNING / DANGER)"]
    FUSE --> INC["Automatic Incident Recorder<br/>(15s Pre + 15s Post Buffer + Snapshot)"]

    BEV --> UI["Live Web Dashboard<br/>http://127.0.0.1:8080"]
    BANNER --> UI
    INC --> UI
```

**Simple analogy:** Think of MineGuard AI like a **smart co-pilot sitting beside the driver**:
1. **Wipes the windshield** (clears fog/night gloom).
2. **Spots other vehicles & headlights** (YOLOv8n + headlight detector).
3. **Remembers each vehicle** (ByteTrack ID `#3`, `#9`, etc.).
4. **Judges how far away it is** (Depth Anything V2).
5. **Draws a radar map from above** (3D Bird's-Eye View).
6. **Warns only when there's real danger** (4-tier lane rules + TTC).
7. **Acts as a black box** (saves video + snapshot automatically on critical events).

---

## 4. Deep Dive Into Every Feature (With Diagrams)

### A. Adaptive Fog & Night Enhancement + "Preview Difference" Modal

In clear weather, we don't waste GPU time enhancing frames. When fog or darkness is detected, the system automatically switches mode:

```mermaid
flowchart LR
    F["Input Frame"] --> CHECK{"Visibility Check"}
    CHECK -->|Dark / Night| N["NIGHT_CLAHE"]
    CHECK -->|Fog / Haze| M["FOG_ADAPTIVE<br/>(Live: LAB CLAHE 3.0)"]
    CHECK -->|Clear| C["CLEAR_BYPASS<br/>(No extra cost)"]

    F -.->|When user clicks<br/>'Preview Difference'| PRE["On-Demand Strong Dehaze<br/>DCP + CLAHE 3.5 + Stretch + Unsharp"]
    PRE --> OUT1["BEFORE: Raw Frame"]
    PRE --> OUT2["AFTER: Fog Cleared"]
    PRE --> OUT3["HEATMAP: 3x Amplified Pixel Diff"]
```

**Measured improvement on `video_fog.mp4` (on-demand preview):**
| Metric | Before (Raw) | After (DCP + CLAHE) | Gain |
| :--- | :---: | :---: | :---: |
| **Contrast (RMS)** | `31.3` | `49.7` | **`+58.8%`** |
| **Edge Sharpness (Laplacian var)** | `31.8` | `226.1` | **`+610.5%`** |
| **Mean Pixel Change (Δ)** | — | `37.9 / 255` | Clear visual recovery |

> **Presentation tip:** Running the heavy DCP + Heatmap **on demand** only when the modal is open gives judges a dramatic visual comparison **without slowing down the live stream**.

---

### B. Monocular Depth Estimation & 3D Bird's-Eye View (BEV)

Normal cameras are **flat (2D)** — objects far away just look smaller. MineGuard uses **Depth Anything V2 Small** (running in **FP16 half-precision on NVIDIA CUDA**) to estimate a depth map from a single camera, then projects it into a **top-down 3D point cloud**:

```mermaid
flowchart LR
    CAM["2D Front Camera View<br/>(Perspective distorted)"] --> D["Depth Anything V2 Small<br/>(Predicts relative depth per pixel)"]
    D --> F["Distance Fusion<br/>(Depth Map + Pinhole Geometry)"]
    D --> P["3D Point-Cloud Projection<br/>(Top-down X / Z ground plane)"]
    F --> M["Metric Distance (e.g., 41.7m)"]
    P --> BEV["3D Bird's-Eye View (BEV)<br/>Clear lane & lateral clearance"]
```

**Why we cache depth every 3 frames:**
- Running **Depth Anything V2 Small** on every single frame is expensive.
- Caching it for 3 frames while **YOLOv8n + ByteTrack** run every frame keeps depth smooth and fast (~20 ms per depth pass on RTX 3050 FP16) while keeping overall tracking real-time.

**How to explain BEV in 1 sentence:**
> *"In a flat camera view it's hard to tell if a truck is in your lane or beside you; the 3D Bird's-Eye View lifts the scene into a top-down view so you immediately see depth and lateral clearance."*

---

### C. The 4-Tier Directional Lane Safety Rules & TTC

Instead of screaming an alarm for every nearby car, MineGuard checks **which lane** the object is in (`lane_offset < 0.38` = same central corridor) and **whether it's closing in or moving away** (`closing_speed_kmh`).

```mermaid
flowchart TD
    OBJ["Tracked Object (with Distance & Closing Speed)"] --> D1{"Distance <= 12m?"}
    D1 -->|Yes| CRIT1["CRITICAL<br/>CRITICAL PROXIMITY"]
    D1 -->|No| H1{"Oncoming bright light<br/>in central lane?"}
    H1 -->|Yes| CRIT2["CRITICAL<br/>DANGER: ONCOMING LIGHT IN LANE"]
    H1 -->|No| L1{"In SAME lane?"}

    L1 -->|Yes| S1{"Closing speed > 1.5 km/h<br/>(Coming toward us)?"}
    S1 -->|Yes| CRIT3["CRITICAL<br/>DANGER: HEAD-ON APPROACH<br/>(Banner: ROAD BLOCKED / DANGER)"]
    S1 -->|No| S2{"Stopped (|speed| <= 1.5)<br/>& dist <= 35m?"}
    S2 -->|Yes| STOP["CRITICAL (<=18m) / CAUTION<br/>VEHICLE STOPPED IN LANE"]
    S2 -->|No| FWD1{"Moving forward / away<br/>(speed < -1.5)?"}
    FWD1 -->|Yes| SAFE1["SAFE<br/>MOVING FORWARD (SAFE)"]
    FWD1 -->|No| DIST["Fallback: Distance / TTC Check"]

    L1 -->|No - Adjacent Lane| A1{"Closing speed > 1.5 km/h?"}
    A1 -->|Yes| WARN["CAUTION<br/>WARNING: ADJACENT APPROACH"]
    A1 -->|No| DIST
```

**Formula for Time-To-Collision (TTC):**

$$\text{TTC (seconds)} = \frac{\text{Distance (meters)}}{\text{Closing Speed (m/s)}}$$

*Example:* If a car is `41.7 m` ahead and closing at `18.2 km/h` (`5.06 m/s`), then $\text{TTC} \approx 41.7 / 5.06 \approx 8.2\text{ s}$.

**Oncoming Headlight Failsafe:**
In dense fog or darkness, you often see **twin bright headlights** before YOLO can recognize the car body. Our `_detect_corridor_hazards()` checks bright spots inside the central road corridor and immediately raises `DANGER: ONCOMING LIGHT IN LANE` as a **CRITICAL** alert.

---

### D. Automatic Incident Recorder (Black-Box System)

Works like an airplane's black box — automatically saves evidence when a real danger occurs, **with zero driver interaction**.

```mermaid
sequenceDiagram
    participant W as Video Worker
    participant B as Rolling RAM Buffer (15s)
    participant R as Incident Recorder
    participant E as Async Encoder Thread
    participant DB as SQLite + Disk (data/incidents/)

    loop Every Frame
        W->>B: Push annotated frame + timestamp
    end
    W->>R: CRITICAL risk (dist <= 25m or TTC <= 3s)<br/>or ROAD BLOCKED (dist <= 30m)
    R->>R: Check 10s cooldown (suppress duplicates)
    R->>B: Grab last 15s of pre-event frames
    loop Next 15s (Post-event)
        W->>R: Append post-event frames
    end
    R->>E: Queue complete clip (non-blocking)
    E->>DB: Save trigger snapshot (.jpg) + MP4 (.mp4) + metadata row
```

- **Cooldown (10s):** Prevents spamming duplicate clips for the exact same event.
- **Dimension Normalization:** Resizes any mismatched frames before writing MP4 so OpenCV FFmpeg doesn't fail when switching video sources.
- **Reset History Button:** Added in the dashboard header — clears SQLite rows, in-memory queues/cooldowns, and saved snapshot/video folders with a confirmation dialog (while keeping `incidents.db` intact).

---

### E. Data Storage Architecture

```mermaid
flowchart LR
    subgraph RAM["In-Memory (Zero Latency)"]
        R1["Rolling Frame Buffer<br/>(deque, ~15s pre-event)"]
        R2["Active Track History<br/>(ByteTrack + velocities)"]
        R3["Latest Frame Refs<br/>(for Difference Preview)"]
    end

    subgraph DB["Embedded SQLite (.db)"]
        D1["data/incidents/incidents.db<br/>(Incident logs & metadata)"]
        D2["data/fleet/fleet.db<br/>(Fleet backend registry/API)"]
    end

    subgraph DISK["Disk / Media Files"]
        F1["data/incidents/YYYYMMDD/<br/>(*_snap.jpg + *.mp4)"]
        F2["data/scenarios/<br/>(Synthetic & real mining videos)"]
        F3["DepthTrack/data/user_uploads/<br/>(Uploaded custom MP4s)"]
    end

    RAM --> DB
    RAM --> DISK
```

> **Note:** We use **SQLite** (built into Python, zero setup, no cloud required). If a judge asks *"Can this scale to PostgreSQL?"*, say: *"Yes — SQLite is used for lightweight edge deployment per vehicle; the schema maps cleanly to PostgreSQL for a central mine server."*

---

## 5. What the Live Dashboard Looks Like

```
┌────────────────────────────────────────────────────────────────────────────┐
│  [MINEGUARD AI]  Mine Vehicle Safety & Real-Time Road Clearance Center     │
│                                     ● Perception Engine Active (RTX 3050)  │
├────────────────────────────────────────────────────────────────────────────┤
│  Video Source: [video_fog.mp4 v]  [+ Upload (.mp4)]  Engine: [Unified v]   │
├────────────────────────────────────────────────────────────────────────────┤
│  [ROAD BLOCKED / DANGER]  DANGER: Vehicle approaching in SAME LANE...  FPS │
├──────────────────────────────────────────────┬─────────────────────────────┤
│  LIVE AI VISION & 3D BEV STREAM              │  ATMOSPHERIC & ROAD INTEL   │
│  [DUAL-PANE]  [Preview Difference] ◄─ CLICK! │  ┌────────────┬───────────┐ │
│  ┌────────────────────┬────────────────────┐ │  │ Clearance  │ Fog Mode  │ │
│  │  Front AI Camera   │  3D Bird's-Eye     │ │  ├────────────┼───────────┤ │
│  │  YOLOv8n + IDs     │  View (BEV)        │ │  │ Pipeline   │ Latency   │ │
│  │  Dist + TTC + Lane │  Point Cloud Grid  │ │  ├────────────┼───────────┤ │
│  │                    │                    │ │  │ Frame ID   │ Obstacles │ │
│  └────────────────────┴────────────────────┘ │  └────────────┴───────────┘ │
│                                              │  ACTIVE TRACKED OBSTACLES   │
│                                              │  Object | Dist | Spd | TTC  │
├──────────────────────────────────────────────┴─────────────────────────────┤
│  AUTOMATIC INCIDENT RECORDER                 [Reset History] ◄─ CLICK!     │
│  [Total]  [Critical]  [Near-Miss]  [Road Obstructions]  [Today's Events]   │
│  Incident ID | Event Type | Severity | Time | TTC/Dist | [View Snapshot]   │
└────────────────────────────────────────────────────────────────────────────┘
```

**Note on Dashboard Evolution (if judges ask):**
- **Removed from UI for clarity:** The simulated Fleet Coordination panel and the heuristic Mine Road Condition Intelligence panel were removed from the dashboard to keep the operator interface focused and lag-free. (Fleet backend API/simulator modules still exist in `src/mineguard_depthtrack/fleet_*.py`.)
- **Restored:** The **3D Bird's-Eye View (BEV)** dual-pane view was restored right beside the live AI feed for top-down spatial awareness.

---

## 6. Project Folder Map (Actual Current Files)

```text
D:\Mineguard_project_2
├── src/mineguard_depthtrack/
│   ├── unified_engine.py     # Core brain: fog/night check, YOLOv8n, ByteTrack, Depth V2, 4-tier rules, BEV
│   ├── service.py            # PerceptionAdapter, BackgroundVideoWorker, DCP fog preview & metrics
│   ├── dashboard.py          # HTTP server + HTML/CSS/JS dashboard + MJPEG stream + API endpoints
│   ├── incident_recorder.py  # Rolling buffer, auto-trigger, snapshot/MP4 saving, SQLite, clear_history()
│   ├── dataset.py            # Manages synthetic & real mining video scenarios (incl. video_fog.mp4)
│   ├── evaluation.py         # Detection & tracking evaluation (IoU, precision, recall, retention)
│   ├── fleet_manager.py      # Backend V2V fleet registry & alerts (API still available)
│   ├── fleet_models.py       # Typed fleet data models & validation
│   └── fleet_simulator.py    # 3-vehicle mining simulator (backend)
├── DepthTrack/               # DepthTrack submodule (detector, depth estimator, tracker, BEV renderer, venv)
├── tests/                    # 7 automated pytest test files (unit, integration, concurrency, regression)
├── data/
│   ├── scenarios/            # Synthetic & real mining videos (clear, light/medium/dense fog, night, quarry)
│   ├── incidents/            # SQLite DB + saved incident snapshots & MP4 clips
│   └── fleet/                # Fleet SQLite DB
├── tools/                    # Utility & benchmark scripts
├── reports/                  # Audit & validation reports
├── README.md                 # Project overview
└── presentationPrepation.md  # THIS GUIDE
```

---

## 7. Technology Stack (Simple Explanation)

| Technology | Role in MineGuard AI | Why We Used It |
| :--- | :--- | :--- |
| **Python 3.13 + OpenCV** | Video capture, CLAHE/DCP image processing, drawing overlays, JPEG/MP4 encoding | Industry standard for fast computer vision prototyping |
| **YOLOv8n (Ultralytics)** | Real-time object detection (cars, trucks, buses, people) | Ultra-fast nano model — runs in ~10 ms on RTX 3050 |
| **ByteTrack** | Multi-object tracking across frames | Gives each vehicle a stable ID so we can compute speed & TTC |
| **Depth Anything V2 Small** | Monocular depth estimation (FP16 on CUDA) | 3D depth from a single normal camera (~20 ms on GPU) |
| **PyTorch + CUDA (RTX 3050)** | GPU acceleration | Offloads AI inference from CPU so laptop stays responsive |
| **SQLite** | Local embedded database | Zero config, fast, reliable on vehicle edge hardware |
| **HTML/CSS/JS + ThreadingHTTPServer** | Live web dashboard & MJPEG stream | Zero heavy frontend framework; concurrent streaming + API |
| **pytest** | Automated testing | Verifies detection, tracking, concurrency, uploads, incidents & regressions |

---

## 8. Live Demo Script (Follow Step-by-Step!)

### Before You Walk On Stage
Open PowerShell inside `D:\Mineguard_project_2` and run:
```powershell
$env:PYTHONPATH="src;DepthTrack/src;D:/MINI_GUARD_PROJECT/MineGuard-AI"; .\DepthTrack\.venv\Scripts\python.exe src/mineguard_depthtrack/dashboard.py
```
Wait ~15–20 seconds until you see: `Local Access: http://127.0.0.1:8080`. Open it in Chrome/Edge.

### During Your 3–5 Minute Demo
1. **Point at the top header & controls (20 sec):**
   - *"This runs live on our RTX 3050 GPU. We can switch between real fog, night, clear, and quarry scenarios, or upload any MP4 video."*
2. **Point at the Dual-Pane Live Stream (45 sec):**
   - *"On the left is YOLOv8n + ByteTrack with fused distance, TTC, and lane-aware risk badges. On the right is the real-time 3D Bird's-Eye View projected from Depth Anything V2."*
3. **Click `Preview Difference` (45 sec — WOW moment!):**
   - *"Because this video is foggy, here you can compare the raw camera frame on the left, strong DCP + CLAHE fog-cleared output on the right, and a 3× amplified difference heatmap showing exactly where haze was removed — plus live contrast and sharpness gains."*
4. **Point at the Road Clearance Banner & Obstacles Table (30 sec):**
   - *"Notice how the banner distinguishes SAFE forward traffic, CAUTION adjacent lane traffic, and CRITICAL same-lane head-on threats with live Time-To-Collision."*
5. **Scroll down to Automatic Incident Recorder (45 sec):**
   - *"When a genuine critical risk occurs, it automatically captures a snapshot and metadata into SQLite. Click **View Snapshot** to inspect the evidence, and **Reset History** to start a clean shift."*

---

## 9. Verified Metrics You Can Quote Confidently

- **Hardware tested:** Windows 11, Python 3.13.1, NVIDIA RTX 3050 Laptop GPU (6 GB VRAM), CUDA FP16
- **Measured stage speeds (profiled on RTX 3050):**
  - YOLOv8n detection: `~9.9 ms`
  - ByteTrack tracking: `~0.2 ms`
  - Depth Anything V2 Small (FP16 GPU): `~20–23 ms` (cached every 3 frames)
  - Corridor / headlight hazard check: `~1.3 ms`
  - Steady-state engine latency after warmup: **`~25.7 ms` (~38–39 FPS)** (dashboard worker paced at `target_fps = 24.0` to keep CPU/GPU cool)
- **Fog-clearance preview on `video_fog.mp4`:**
  - Contrast (RMS): `31.3 → 49.7` (**`+58.8%`**)
  - Edge sharpness: `31.8 → 226.1` (**`+610.5%`**)
- **Automated tests:** All **36 tests pass** across 7 test files (including concurrency, upload validation, dataset ground truth, incident recorder, fleet backend, and regression tests).

---

## 10. Top 12 Questions Judges Might Ask (With Short, Confident Answers)

1. **Why not just use LiDAR?**
   > *"LiDAR costs thousands of dollars per truck and is fragile under heavy mining vibration and dust. Our software gives usable 3D depth and BEV awareness from a single low-cost camera."*
2. **How do you get 3D distance from a 2D camera?**
   > *"We use Depth Anything V2 Small (a monocular depth neural network) fused with pinhole camera geometry based on the bounding box size and vehicle class."*
3. **Is the distance 100% radar-accurate?**
   > *"No — monocular depth produces relative/fused estimates, not calibrated LiDAR ground truth. For production deployment on a specific haul truck, we would calibrate camera intrinsics and mount height."*
4. **How does it handle fog and night?**
   > *"It measures scene brightness and fog density automatically. At night it applies low-light CLAHE; in fog it applies fast LAB CLAHE for live detection, and we also have Dark Channel Prior (DCP) dehazing in our pipeline and difference preview."*
5. **What is ByteTrack and why do you need it?**
   > *"YOLO only sees one frame at a time. ByteTrack links detections across frames with consistent IDs (like `CAR #9`), which lets us measure closing speed and Time-To-Collision (TTC)."*
6. **What stops false alarms on normal traffic?**
   > *"Our 4-tier directional lane rules check both lane position and closing speed. A vehicle moving forward ahead of you is labeled SAFE instead of triggering a critical alarm."*
7. **What happens if YOLO misses a car in thick fog?**
   > *"Our corridor failsafe scans the central lane for bright oncoming headlight blobs and high-gradient silhouettes and raises a CRITICAL warning even before the car body is recognizable."*
8. **How do you keep CPU/GPU usage low on a laptop?**
   > *"Both YOLOv8n and Depth Anything V2 run on the CUDA GPU (depth in FP16, cached every 3 frames). The video worker uses balanced sleep pacing, and the heavy DCP preview only runs when the modal is open."*
9. **What database do you use?**
   > *"Embedded SQLite (`data/incidents/incidents.db`) for zero-setup edge storage, paired with local `.jpg`/`.mp4` files and a 15-second in-memory rolling buffer. It can be swapped to PostgreSQL for a central mine server."*
10. **Why is the Incident Recorder asynchronous?**
    > *"Writing MP4 video directly inside the camera loop would freeze the live feed. A background queue and encoder thread keep live detection smooth."*
11. **How did you test the project?**
    > *"We have 36 passing automated pytest tests covering synthetic and real mining datasets, ground-truth validation (100 entries), IoU & class mismatch checks, concurrent MJPEG streaming + uploads, incident recording, and regression audits."*
12. **What are the current limitations / future work?**
    > *"1) Distances are monocular estimates pending physical camera calibration. 2) A dedicated mining-specific dataset (fine-tuned YOLOv8 for haul trucks/excavators) would improve accuracy over COCO weights. 3) Edge deployment to Jetson Orin + central PostgreSQL/fleet dashboard for multi-truck sync."*

---

## 11. Quick Glossary (Zero-Jargon Cheat Sheet)

- **Monocular Depth:** Estimating how far things are using just **one** camera (like covering one eye and using context/size).
- **BEV (Bird's-Eye View):** A top-down map view, like looking down from a drone above the truck.
- **YOLOv8n:** "You Only Look Once" version 8 (nano) — a fast AI model that draws boxes around objects.
- **ByteTrack:** Algorithm that tracks each detected object across frames so its ID doesn't change.
- **TTC (Time-To-Collision):** How many seconds until impact if both vehicles keep their current speed.
- **CLAHE:** Smart contrast boost that brings out details hidden in fog or shadows without blowing out bright spots.
- **DCP (Dark Channel Prior):** Physics-based dehazing algorithm that estimates fog thickness and removes the gray veil.
- **FP16:** Half-precision math on the GPU — about 2× faster and uses half the memory with nearly identical accuracy.
- **CUDA:** NVIDIA's platform that runs AI models on the GPU instead of the CPU.
- **MJPEG:** Simple live video stream sent as rapid JPEG images over HTTP to the browser.
- **SQLite:** A lightweight database stored in a single `.db` file — no server setup needed.
- **Rolling Buffer:** A fixed-size memory loop that always holds the last 15 seconds of video (oldest frames auto-drop).
- **IoU (Intersection over Union):** Score from 0 to 1 measuring how closely a predicted box overlaps the true box.

---

## 12. 5-Minute Morning Revision Checklist

- [ ] Read the **30-Second Elevator Pitch** out loud twice.
- [ ] Trace the **System Architecture Diagram** with your finger once.
- [ ] Know the 4 lane rules: **Safe (moving forward)**, **Caution (adjacent lane)**, **Danger (same lane head-on / oncoming light)**, **Stopped in lane**.
- [ ] Know the key numbers: **RTX 3050 CUDA FP16**, **~25 ms latency**, **+58.8% contrast / +610.5% sharpness** on `video_fog.mp4`, **36 passing tests**.
- [ ] Test the dashboard command once before presenting and open `http://127.0.0.1:8080`.
