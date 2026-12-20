# MineGuard AI — Dashboard Baseline Inspection Report

**Date:** 2026-12-20  
**Branch:** `main` (HEAD `1c0c860`)  
**Status:** Inspection only — no application code moved or rewritten.

---

## 1. Environment & Key Findings

- **Python:** System `Python 3.13.1` (`cv2 5.0.0`, `numpy 2.3.1`, `torch 2.14.0+cpu`, `ultralytics 8.4.194`, `pytest 9.1.1`, `supervision 0.25.1`).
- **Virtual environment note:** `DepthTrack\.venv\Scripts\python.exe` referenced in `README.md` is **not present** in this workspace.
- **Design spec note:**
  - `mineguard/design.md` (21,760 bytes) — present and populated (untracked).
  - `MineGuard_AI_Dashboard_Design_Specification.md` (21,165 bytes) — present at workspace root.
- **Untracked files in `mineguard/`:**
  - `MineGuard_AI_Dashboard_Implementation_and_Project_Organisation_v2.md`
  - `design.md`

---

## 2. Application Overview

| Item | Finding |
|---|---|
| **Frontend technology** | Vanilla HTML/CSS/JavaScript embedded as `HTML_DASHBOARD` triple-quoted string inside `src/mineguard_depthtrack/dashboard.py` (lines 84–842) |
| **Web server** | Python stdlib `http.server.ThreadingHTTPServer` + `BaseHTTPRequestHandler` (`DashboardHTTPRequestHandler`) |
| **Application entry point** | `src/mineguard_depthtrack/dashboard.py` (`start_dashboard_server(host="0.0.0.0", port=8080)`) |
| **Startup command** | `python -u .\src\mineguard_depthtrack\dashboard.py` (with `PYTHONPATH="src;DepthTrack\src"` recommended; `DepthTrack\.venv` absent) |
| **Default URL** | `http://127.0.0.1:8080` |
| **Dashboard files** | Single file: `src/mineguard_depthtrack/dashboard.py` (1,335 lines) |
| **Core service adapter** | `src/mineguard_depthtrack/service.py` (`PerceptionAdapter`, `BackgroundVideoWorker`) |

---

## 3. Actual Backend Routes & Stream Mechanism

### GET Routes
| Route | Description |
|---|---|
| `/`, `/index.html` | Serves `HTML_DASHBOARD` HTML page |
| `/stream.mjpg` | MJPEG stream (`multipart/x-mixed-replace; boundary=FRAME`), ~30ms loop polling `worker.get_latest_data()` |
| `/api/telemetry` | Latest JSON telemetry from `worker.get_latest_data()` (`Cache-Control: no-cache`) |
| `/api/fleet/summary` | `adapter.fleet_manager.get_fleet_summary()` |
| `/api/fleet/vehicles` | `adapter.fleet_manager.get_all_vehicles()` |
| `/api/fleet/alerts` | `adapter.fleet_manager.get_active_alerts()` |
| `/api/fleet/hazards` | `adapter.fleet_manager.get_shared_hazards()` |
| `/api/incidents/summary` | `adapter.incident_recorder.get_summary()` |
| `/api/incidents/list` | `adapter.incident_recorder.get_all_incidents()` |
| `/api/incidents/snapshot?id=...&path=...` | Serves JPEG incident snapshot |
| `/api/incidents/video?id=...` | Serves MP4 incident video clip |
| `/api/set_source?source=...` | Switches source (`live_camera` or key in `AVAILABLE_VIDEOS`) |
| `/api/set_live_fog?level=...` | Sets live fog simulation level via `worker.set_live_fog(level)` |
| `/api/set_engine?engine=...` | Switches perception engine via `adapter.set_engine(engine_req)` |
| `/api/preview/raw` | JPEG raw frame preview from `adapter.get_preview_frame_jpeg("raw")` |
| `/api/preview/enhanced` | JPEG enhanced frame preview from `adapter.get_preview_frame_jpeg("enhanced")` |
| `/api/preview/diff` | JPEG diff frame preview from `adapter.get_preview_frame_jpeg("diff")` |
| `/api/preview/stats` | JSON preview metrics from `adapter.get_preview_metrics()` |

### POST Routes
| Route | Description |
|---|---|
| `/api/incidents/reset` | Clears incident history via `adapter.incident_recorder.clear_history()` |
| `/api/fleet/register` | Registers vehicle via `adapter.fleet_manager.register_vehicle(...)` |
| `/api/fleet/telemetry` | Ingests `TelemetryMessage` via `adapter.fleet_manager.ingest_telemetry(telem)` |
| `/api/upload_video` | Streaming MP4 upload (max 500 MB) to `DepthTrack/data/user_uploads/`, validates decodability with OpenCV, switches source |

---

## 4. Current Frontend Data Integration

- **Live video:** `<img id="stream-img" src="/stream.mjpg">`
- **Telemetry polling:** `setInterval(updateTelemetry, 400)` → `GET /api/telemetry`
- **Incidents polling:** `setInterval(updateIncidents, 3500)` → `GET /api/incidents/summary` & `GET /api/incidents/list`
- **Enhancement diff preview:** `setInterval(refreshDifferencePreview, 600)` (when modal open) → `GET /api/preview/stats`, `/api/preview/raw`, `/api/preview/enhanced`, `/api/preview/diff`
- **Controls:** `toggleLiveCamera()`, `setLiveFog(level)`, `changeVideoSource()`, `changeEngine()`, `uploadCustomVideo()`, `resetIncidentHistory()`
- **Note on Fleet UI:** Fleet backend endpoints (`/api/fleet/*`) are active in `dashboard.py` and `FleetSimulator` starts automatically in `PerceptionAdapter.__init__`, **but the current HTML/JS does not yet poll `/api/fleet/*`**.

---

## 5. Existing Tests

Files present in `tests/`:
1. `test_dashboard_concurrency_upload.py`
2. `test_dashboard_integration.py`
3. `test_dataset_evaluation.py`
4. `test_fleet_coordination.py`
5. `test_incident_recorder.py`
6. `test_regression_audit.py`
7. `test_unified_integration.py`

**Intended test command:**
```powershell
$env:PYTHONPATH="src;DepthTrack\src"
python -m pytest tests/ -v
```

**Baseline run status:** `pytest --collect-only` timed out (>10s) on first run and was cancelled; likely due to heavy imports (`torch` / `ultralytics`) during collection. Full baseline test execution should be run during Phase 0 with a higher timeout before modifying code.

---

## 6. Safe-to-Change vs Protected Files

### Safe to change (for Dashboard UI Phases 1–2)
- `src/mineguard_depthtrack/dashboard.py` — UI portion only (`HTML_DASHBOARD` string; keep all HTTP routes, handlers, and response schemas unchanged)
- New extracted static UI files if separating presentation in Phase 1 (e.g. `src/mineguard_depthtrack/static/` or `templates/`)
- `reports/maintenance/*` (documentation)
- `README.md` (Phase 5 documentation update)

### Protected (do NOT modify logic/schemas)
- `src/mineguard_depthtrack/unified_engine.py`
- `src/mineguard_depthtrack/service.py`
- `src/mineguard_depthtrack/incident_recorder.py`
- `src/mineguard_depthtrack/fleet_manager.py`
- `src/mineguard_depthtrack/fleet_models.py`
- `src/mineguard_depthtrack/fleet_simulator.py`
- `src/mineguard_depthtrack/dataset.py`
- `src/mineguard_depthtrack/evaluation.py`
- `DepthTrack/` (subsystem, weights, configs, data)
- `data/` (scenarios, ground_truth, `video_fog.mp4`)
- `mineguard_hardware.py`, `mineguard_sensor_data.csv`
