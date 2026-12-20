# MineGuard AI — Dashboard API Map

This document records the actual HTTP routes exposed by `src/mineguard_depthtrack/dashboard.py` (`DashboardHTTPRequestHandler`).

## Static & Page Routes

| Route | Method | Output | Consumer |
|---|---|---|---|
| `/` | GET | `text/html; charset=utf-8` (`static/index.html`) | Browser shell |
| `/index.html` | GET | `text/html; charset=utf-8` (`static/index.html`) | Browser shell |
| `/static/css/dashboard.css` | GET | `text/css; charset=utf-8` | Dashboard styles |
| `/static/js/dashboard.js` | GET | `application/javascript; charset=utf-8` | Dashboard client |
| `/static/*` | GET | Allowed MIME types inside `STATIC_DIR` only; `404` otherwise (path traversal blocked) | Static assets |

## Live Stream & Telemetry

| Route | Method | Query / Body | Output | Consumer |
|---|---|---|---|---|
| `/stream.mjpg` | GET | None | `multipart/x-mixed-replace; boundary=FRAME` JPEG stream (~30 ms loop) | Live Camera panel |
| `/api/telemetry` | GET | Optional `?t=` cache buster | JSON telemetry dict from `worker.get_latest_data()` (`system_status`, `active_engine`, `road_status`, `road_status_class`, `road_status_detail`, `fog_condition`, `pipeline_mode`, `fps`, `latency_ms`, `worker_frame_id`, `active_vehicles_count`, `vehicles[]`) | Summary cards, Safety panel, Telemetry panel (400 ms poll) |

## Source, Engine & Enhancement Controls

| Route | Method | Query / Body | Output | Consumer |
|---|---|---|---|---|
| `/api/set_source` | GET | `?source=live_camera` or key in `AVAILABLE_VIDEOS` | `{ "success": bool, "source": str }` | Source selector & Live Camera toggle |
| `/api/set_live_fog` | GET | `?level=none\|light\|medium\|dense` | `{ "success": true, "level": str }` | Live Camera fog simulation bar |
| `/api/set_engine` | GET | `?engine=UnifiedMineGuardPerception\|MineGuardIntegratedSystem` | `{ "success": bool, "active_engine": str, "is_fallback": bool, "error": str\|null }` | Engine selector |
| `/api/upload_video` | POST | Raw video body + `?filename=...` (max 500 MB) | `{ "success": bool, "source_key": str, "filename": str }` (`400`/`422` on invalid input) | `+ Upload MP4` button |
| `/api/preview/raw` | GET | Optional `?t=` | `image/jpeg` (`404` if unavailable) | Enhancement preview & Comparison modal |
| `/api/preview/enhanced` | GET | Optional `?t=` | `image/jpeg` (`404` if unavailable) | Enhancement preview & Comparison modal |
| `/api/preview/diff` | GET | Optional `?t=` | `image/jpeg` (`404` if unavailable) | Enhancement preview & Comparison modal |
| `/api/preview/stats` | GET | Optional `?t=` | `{ "available": bool, "contrast_before", "contrast_after", "contrast_gain_pct", "sharpness_before", "sharpness_after", "sharpness_gain_pct", "mean_pixel_delta" }` | Enhancement metrics |

## Incident Recorder

| Route | Method | Query / Body | Output | Consumer |
|---|---|---|---|---|
| `/api/incidents/summary` | GET | Optional `?t=` | JSON summary (`total_incidents`, `critical_incidents`, `near_misses`, `road_hazard_incidents`, `today_incidents`) | Recent Incidents summary row (3500 ms poll) |
| `/api/incidents/list` | GET | Optional `?t=` | JSON array of incident dicts | Recent Incidents table (3500 ms poll) |
| `/api/incidents/snapshot` | GET | `?id=...&path=...` | `image/jpeg` (`404` if missing) | Incident Snapshot modal |
| `/api/incidents/video` | GET | `?id=...` | `video/mp4` (`404` if missing) | Incident clip download/review |
| `/api/incidents/reset` | POST | None | Result dict from `incident_recorder.clear_history()` | `Reset History` button |

## Fleet Coordination

| Route | Method | Query / Body | Output | Consumer |
|---|---|---|---|---|
| `/api/fleet/summary` | GET | Optional `?t=` | Fleet summary JSON | Fleet panel summary cards (3000 ms poll) |
| `/api/fleet/vehicles` | GET | Optional `?t=` | JSON array of registered vehicles | Fleet vehicles table |
| `/api/fleet/alerts` | GET | Optional `?t=` | JSON array of proximity alerts | Fleet alerts table |
| `/api/fleet/hazards` | GET | Optional `?t=` | JSON array of shared hazards | Fleet alerts table |
| `/api/fleet/register` | POST | JSON `{ vehicle_id, vehicle_name, vehicle_type, is_simulated }` | `{ "success": bool, "message": str }` | External / API clients |
| `/api/fleet/telemetry` | POST | JSON matching `TelemetryMessage` fields | `{ "success": bool, "message": str }` | External / API clients |
