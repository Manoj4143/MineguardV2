# MineGuard AI — Beginner-Friendly File Map

This map explains the main folders and files in the repository. Per the v2 compatibility note, `src/mineguard_depthtrack/` and `DepthTrack/` remain in place so all existing Python imports, scripts, model paths, and tests continue to work without breakage.

| Path | What It Does | Status |
|---|---|---|
| `src/mineguard_depthtrack/dashboard.py` | Threaded HTTP server, MJPEG streaming, REST routes, and static UI loader | Updated (UI extracted; backend unchanged) |
| `src/mineguard_depthtrack/static/index.html` | Dashboard HTML structure following `design.md` | New (extracted UI) |
| `src/mineguard_depthtrack/static/css/dashboard.css` | Dark charcoal + lime-green styling, responsive layout, tokens | New (extracted UI) |
| `src/mineguard_depthtrack/static/js/dashboard.js` | Frontend API client, polling, view switching, modals, controls | New (extracted UI) |
| `src/mineguard_depthtrack/service.py` | `PerceptionAdapter` and `BackgroundVideoWorker` | Protected (unchanged) |
| `src/mineguard_depthtrack/unified_engine.py` | YOLO detection, ByteTrack tracking, depth, 4-tier safety rules, BEV | Protected (unchanged) |
| `src/mineguard_depthtrack/incident_recorder.py` | Rolling buffer, evidence snapshots, MP4 clips, SQLite | Protected (unchanged) |
| `src/mineguard_depthtrack/fleet_manager.py` | Fleet registry, proximity alerts, shared hazards | Protected (unchanged) |
| `src/mineguard_depthtrack/fleet_models.py` | Fleet schemas (`TelemetryMessage`, etc.) | Protected (unchanged) |
| `src/mineguard_depthtrack/fleet_simulator.py` | Simulated mining fleet telemetry generator | Protected (unchanged) |
| `src/mineguard_depthtrack/dataset.py` | Scenario cataloging and annotation validation | Protected (unchanged) |
| `src/mineguard_depthtrack/evaluation.py` | Detection and tracking ground-truth evaluation | Protected (unchanged) |
| `DepthTrack/` | Perception subsystem, model weights, YAML configs, user uploads | Protected (unchanged) |
| `data/` | Mining test videos, ground truth labels, `video_fog.mp4` | Protected (unchanged) |
| `tests/` | Automated pytest integration and regression test suites (36 tests) | Protected (unchanged) |
| `tools/` | Benchmark, validation, and inspection scripts | Protected (unchanged) |
| `reports/maintenance/` | Baseline report, API map, and file map | Documentation |
| `mineguard_hardware.py` | Hardware/sensor integration script | Protected (unchanged) |
| `mineguard_sensor_data.csv` | Sample sensor CSV data | Protected (unchanged) |
| `design.md` | Visual design specification (single source of truth for UI appearance) | Reference |
| `MineGuard_AI_Dashboard_Implementation_and_Project_Organisation_v2.md` | Implementation safety and organisation plan | Reference |
