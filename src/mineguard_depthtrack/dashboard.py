"""MineGuard AI - Interactive Web-Based Monitoring Dashboard.

Integrated with UnifiedMineGuardPerception perception engine,
ThreadingHTTPServer concurrency, validated streaming uploads,
and fallback engine support.

Features:
1. Mine Fleet Coordination (Feature 3)
2. Mine Road Condition Intelligence (Feature 2)
3. Automatic Incident Recorder (Feature 1)
"""

from collections import deque
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import json
import logging
from pathlib import Path
import re
import sys
import threading
import time
from typing import Optional, Dict, Any
import urllib.parse

import cv2
import numpy as np

# Ensure root paths are in sys.path
SRC_DIR = Path(__file__).resolve().parent
REPO_ROOT = SRC_DIR.parent.parent
DEPTHTRACK_SRC = REPO_ROOT / "DepthTrack" / "src"
MINEGUARD_FALLBACK_DIR = Path("D:/MINI_GUARD_PROJECT/MineGuard-AI")

for p in [str(SRC_DIR), str(REPO_ROOT / "src"), str(DEPTHTRACK_SRC), str(MINEGUARD_FALLBACK_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from mineguard_depthtrack.service import PerceptionAdapter, BackgroundVideoWorker
from mineguard_depthtrack.dataset import MineGuardDatasetManager
from mineguard_depthtrack.fleet_models import TelemetryMessage

logger = logging.getLogger("MineGuardDashboard")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

UPLOAD_DIR = REPO_ROOT / "DepthTrack" / "data" / "user_uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Maximum upload size limit: 500 MB
MAX_UPLOAD_SIZE = 500 * 1024 * 1024

# Load Organized Datasets (Group A: Synthetic Testing & Group B: Real Mining Testing)
dataset_manager = MineGuardDatasetManager()
AVAILABLE_SCENARIOS = dataset_manager.get_available_scenarios()

AVAILABLE_VIDEOS = {}
for k, v in AVAILABLE_SCENARIOS.items():
    if Path(v["path"]).exists():
        AVAILABLE_VIDEOS[k] = v["path"]

# Fallback compatibility keys for legacy references
if "synthetic_clear" in AVAILABLE_VIDEOS:
    AVAILABLE_VIDEOS["mine_clear"] = AVAILABLE_VIDEOS["synthetic_clear"]
if "synthetic_light_fog" in AVAILABLE_VIDEOS:
    AVAILABLE_VIDEOS["mine_light_fog"] = AVAILABLE_VIDEOS["synthetic_light_fog"]
if "synthetic_dense_fog" in AVAILABLE_VIDEOS:
    AVAILABLE_VIDEOS["mine_dense_fog"] = AVAILABLE_VIDEOS["synthetic_dense_fog"]
if "synthetic_night" in AVAILABLE_VIDEOS:
    AVAILABLE_VIDEOS["mine_night"] = AVAILABLE_VIDEOS["synthetic_night"]
if "synthetic_sample" in AVAILABLE_VIDEOS:
    AVAILABLE_VIDEOS["sample_test"] = AVAILABLE_VIDEOS["synthetic_sample"]
if "real_mine_truck" in AVAILABLE_VIDEOS:
    AVAILABLE_VIDEOS["mine_truck"] = AVAILABLE_VIDEOS["real_mine_truck"]

# Global Controller State
DEFAULT_SOURCE = "real_fog_user" if "real_fog_user" in AVAILABLE_VIDEOS else ("real_mine_truck" if "real_mine_truck" in AVAILABLE_VIDEOS else "mine_clear")
current_source_key = DEFAULT_SOURCE
current_source_path = AVAILABLE_VIDEOS[DEFAULT_SOURCE]

adapter: Optional[PerceptionAdapter] = None
worker: Optional[BackgroundVideoWorker] = None
server_instance: Optional[ThreadingHTTPServer] = None
server_running = True

STATIC_DIR = SRC_DIR / "static"
STATIC_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


def load_dashboard_html() -> str:
    """Loads the extracted dashboard HTML shell from static/index.html."""
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return index_path.read_text(encoding="utf-8")
    return "<!DOCTYPE html><html><body><h1>MineGuard AI</h1><p>Dashboard UI file static/index.html not found.</p></body></html>"


HTML_DASHBOARD = load_dashboard_html()


class DashboardHTTPRequestHandler(BaseHTTPRequestHandler):
    """Handles web requests, telemetry, engine selection, MJPEG stream, and uploads concurrently."""

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path in ("/", "/index.html"):
            html_bytes = load_dashboard_html().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(html_bytes)))
            self.end_headers()
            self.wfile.write(html_bytes)

        elif parsed.path.startswith("/static/"):
            rel_path = parsed.path[len("/static/"):]
            candidate = (STATIC_DIR / rel_path).resolve()
            static_root = STATIC_DIR.resolve()
            if (
                candidate.is_file()
                and static_root in candidate.parents
                and candidate.suffix.lower() in STATIC_MIME_TYPES
            ):
                content = candidate.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", STATIC_MIME_TYPES[candidate.suffix.lower()])
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_response(404)
                self.end_headers()

        elif parsed.path == "/api/telemetry":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            if worker is not None:
                _, telemetry = worker.get_latest_data()
            else:
                telemetry = {"system_status": "OFFLINE", "active_engine": "NONE"}

            self.wfile.write(json.dumps(telemetry).encode("utf-8"))

        # --- FEATURE 3: FLEET COORDINATION ENDPOINTS ---
        elif parsed.path == "/api/fleet/summary":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = adapter.fleet_manager.get_fleet_summary() if adapter and hasattr(adapter, "fleet_manager") else {}
            self.wfile.write(json.dumps(data).encode("utf-8"))

        elif parsed.path == "/api/fleet/vehicles":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = adapter.fleet_manager.get_all_vehicles() if adapter and hasattr(adapter, "fleet_manager") else []
            self.wfile.write(json.dumps(data).encode("utf-8"))

        elif parsed.path == "/api/fleet/alerts":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = adapter.fleet_manager.get_active_alerts() if adapter and hasattr(adapter, "fleet_manager") else []
            self.wfile.write(json.dumps(data).encode("utf-8"))

        elif parsed.path == "/api/fleet/hazards":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = adapter.fleet_manager.get_shared_hazards() if adapter and hasattr(adapter, "fleet_manager") else []
            self.wfile.write(json.dumps(data).encode("utf-8"))

        # --- FEATURE 1: AUTOMATIC INCIDENT RECORDER ENDPOINTS ---
        elif parsed.path == "/api/incidents/summary":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = adapter.incident_recorder.get_summary() if adapter and hasattr(adapter, "incident_recorder") else {}
            self.wfile.write(json.dumps(data).encode("utf-8"))

        elif parsed.path == "/api/incidents/list":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = adapter.incident_recorder.get_all_incidents() if adapter and hasattr(adapter, "incident_recorder") else []
            self.wfile.write(json.dumps(data).encode("utf-8"))

        elif parsed.path == "/api/incidents/snapshot":
            query = urllib.parse.parse_qs(parsed.query)
            inc_id = query.get("id", [""])[0]
            req_path = query.get("path", [""])[0]
            target_file = None

            if req_path and Path(req_path).exists() and Path(req_path).is_file():
                p = Path(req_path)
                if p.suffix.lower() in (".jpg", ".jpeg", ".png"):
                    target_file = p

            if target_file is None and adapter and hasattr(adapter, "incident_recorder"):
                incidents = adapter.incident_recorder.get_all_incidents()
                for inc in incidents:
                    if inc.get("incident_id") == inc_id:
                        p = Path(inc.get("video_path", ""))
                        if p.suffix.lower() in (".jpg", ".jpeg", ".png") and p.exists():
                            target_file = p
                            break
                        # Check companion snapshot next to mp4
                        snap_candidate = p.parent / f"{inc_id}_snap.jpg"
                        if snap_candidate.exists():
                            target_file = snap_candidate
                            break

            if target_file and target_file.exists():
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(target_file.stat().st_size))
                self.end_headers()
                with open(target_file, "rb") as sf:
                    self.wfile.write(sf.read())
            else:
                self.send_response(404)
                self.end_headers()

        elif parsed.path == "/api/incidents/video":
            query = urllib.parse.parse_qs(parsed.query)
            inc_id = query.get("id", [""])[0]
            video_file = None
            if adapter and hasattr(adapter, "incident_recorder"):
                incidents = adapter.incident_recorder.get_all_incidents()
                for inc in incidents:
                    if inc.get("incident_id") == inc_id:
                        p = Path(inc.get("video_path", ""))
                        if p.exists() and p.is_file():
                            video_file = p
                            break

            if video_file:
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(video_file.stat().st_size))
                self.end_headers()
                with open(video_file, "rb") as vf:
                    self.wfile.write(vf.read())
            else:
                self.send_response(404)
                self.end_headers()

        elif parsed.path == "/api/set_source":
            query = urllib.parse.parse_qs(parsed.query)
            src_key = query.get("source", [DEFAULT_SOURCE])[0]
            global current_source_key, current_source_path

            success = False
            if src_key == "live_camera":
                current_source_key = "live_camera"
                current_source_path = "camera:0"
                if worker is not None:
                    worker.switch_source(current_source_path)
                success = True
            elif src_key in AVAILABLE_VIDEOS:
                current_source_key = src_key
                current_source_path = AVAILABLE_VIDEOS[src_key]
                if worker is not None:
                    worker.switch_source(current_source_path)
                success = True

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"success": success, "source": current_source_key}).encode("utf-8"))

        elif parsed.path == "/api/set_live_fog":
            query = urllib.parse.parse_qs(parsed.query)
            level = query.get("level", ["none"])[0]
            applied = worker.set_live_fog(level) if worker is not None else "none"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "level": applied}).encode("utf-8"))

        elif parsed.path == "/api/set_engine":
            query = urllib.parse.parse_qs(parsed.query)
            engine_req = query.get("engine", ["UnifiedMineGuardPerception"])[0]

            success = False
            err_msg = None
            if adapter is not None:
                success = adapter.set_engine(engine_req)
                if not success:
                    err_msg = adapter.initialization_error

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "success": success,
                "active_engine": adapter.active_engine_name if adapter else "NONE",
                "is_fallback": adapter.is_fallback_active if adapter else True,
                "error": err_msg
            }).encode("utf-8"))

        elif parsed.path == "/api/preview/raw":
            img_bytes = adapter.get_preview_frame_jpeg("raw") if adapter and hasattr(adapter, "get_preview_frame_jpeg") else None
            if img_bytes:
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Content-Length", str(len(img_bytes)))
                self.end_headers()
                self.wfile.write(img_bytes)
            else:
                self.send_response(404)
                self.end_headers()

        elif parsed.path == "/api/preview/enhanced":
            img_bytes = adapter.get_preview_frame_jpeg("enhanced") if adapter and hasattr(adapter, "get_preview_frame_jpeg") else None
            if img_bytes:
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Content-Length", str(len(img_bytes)))
                self.end_headers()
                self.wfile.write(img_bytes)
            else:
                self.send_response(404)
                self.end_headers()

        elif parsed.path == "/api/preview/diff":
            img_bytes = adapter.get_preview_frame_jpeg("diff") if adapter and hasattr(adapter, "get_preview_frame_jpeg") else None
            if img_bytes:
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Content-Length", str(len(img_bytes)))
                self.end_headers()
                self.wfile.write(img_bytes)
            else:
                self.send_response(404)
                self.end_headers()

        elif parsed.path == "/api/preview/stats":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = adapter.get_preview_metrics() if adapter and hasattr(adapter, "get_preview_metrics") else {"available": False}
            self.wfile.write(json.dumps(data).encode("utf-8"))

        elif parsed.path == "/stream.mjpg":
            self.send_response(200)
            self.send_header("Age", "0")
            self.send_header("Cache-Control", "no-cache, private")
            self.send_header("Pragma", "no-cache")
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=FRAME")
            self.end_headers()

            try:
                last_frame_bytes = None
                while server_running:
                    if worker is not None:
                        frame_bytes, _ = worker.get_latest_data()
                        if frame_bytes is not None and frame_bytes != last_frame_bytes:
                            self.wfile.write(b"--FRAME\r\n")
                            self.send_header("Content-Type", "image/jpeg")
                            self.send_header("Content-Length", str(len(frame_bytes)))
                            self.end_headers()
                            self.wfile.write(frame_bytes)
                            self.wfile.write(b"\r\n")
                            last_frame_bytes = frame_bytes

                    time.sleep(0.030)  # Smooth 30+ FPS transmission
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/api/incidents/reset":
            try:
                if adapter and hasattr(adapter, "incident_recorder"):
                    result = adapter.incident_recorder.clear_history()
                else:
                    result = {"success": False, "error": "Incident recorder module unavailable"}
                self.send_response(200 if result.get("success") else 500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(json.dumps(result).encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))

        elif parsed.path == "/api/fleet/register":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")
            try:
                payload = json.loads(body)
                v_id = payload.get("vehicle_id")
                v_name = payload.get("vehicle_name", v_id)
                v_type = payload.get("vehicle_type", "HAUL_TRUCK")
                is_sim = payload.get("is_simulated", False)
                if adapter and hasattr(adapter, "fleet_manager"):
                    success, msg = adapter.fleet_manager.register_vehicle(v_id, v_name, v_type, is_sim)
                else:
                    success, msg = False, "Fleet manager unavailable"
                self.send_response(200 if success else 400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": success, "message": msg}).encode("utf-8"))
            except Exception as e:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))

        elif parsed.path == "/api/fleet/telemetry":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")
            try:
                payload = json.loads(body)
                telem = TelemetryMessage(
                    vehicle_id=payload.get("vehicle_id", ""),
                    timestamp=payload.get("timestamp", time.time()),
                    latitude=payload.get("latitude"),
                    longitude=payload.get("longitude"),
                    speed_kmh=payload.get("speed_kmh"),
                    heading_deg=payload.get("heading_deg"),
                    camera_status=payload.get("camera_status", "ONLINE"),
                    perception_status=payload.get("perception_status", "ACTIVE"),
                    is_simulated=payload.get("is_simulated", False)
                )
                if adapter and hasattr(adapter, "fleet_manager"):
                    success, msg = adapter.fleet_manager.ingest_telemetry(telem)
                else:
                    success, msg = False, "Fleet manager unavailable"
                self.send_response(200 if success else 400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": success, "message": msg}).encode("utf-8"))
            except Exception as e:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))

        elif parsed.path == "/api/upload_video":
            content_length_str = self.headers.get("Content-Length")
            if not content_length_str:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": "Missing Content-Length"}).encode("utf-8"))
                return

            try:
                content_length = int(content_length_str)
            except ValueError:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": "Invalid Content-Length"}).encode("utf-8"))
                return

            if content_length <= 0:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": "Uploaded video file is empty (0 bytes)"}).encode("utf-8"))
                return

            if content_length > MAX_UPLOAD_SIZE:
                self.send_response(413)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": f"File exceeds maximum allowed limit of {MAX_UPLOAD_SIZE // (1024*1024)} MB"}).encode("utf-8"))
                return

            # Sanitize filename
            query = urllib.parse.parse_qs(parsed.query)
            raw_filename = query.get("filename", ["video.mp4"])[0]
            clean_name = re.sub(r"[^a-zA-Z0-9_\.-]", "_", Path(raw_filename).name)
            if not clean_name.lower().endswith(".mp4"):
                clean_name = f"{Path(clean_name).stem}.mp4"
            if not clean_name or clean_name == ".mp4":
                clean_name = "user_video.mp4"

            timestamp_str = int(time.time())
            save_name = f"{Path(clean_name).stem}_{timestamp_str}.mp4"
            save_path = UPLOAD_DIR / save_name

            # Stream-read payload safely
            chunk_size = 1024 * 1024
            bytes_left = content_length

            try:
                with open(save_path, "wb") as f_out:
                    while bytes_left > 0:
                        read_len = min(chunk_size, bytes_left)
                        chunk = self.rfile.read(read_len)
                        if not chunk:
                            break
                        f_out.write(chunk)
                        bytes_left -= len(chunk)
            except Exception as e:
                if save_path.exists():
                    save_path.unlink()
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": f"Write failed: {str(e)}"}).encode("utf-8"))
                return

            # Validate uploaded file
            if not save_path.exists() or save_path.stat().st_size == 0:
                if save_path.exists():
                    save_path.unlink()
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": "Uploaded video file is empty"}).encode("utf-8"))
                return

            # OpenCV VideoCapture validation
            cap_test = cv2.VideoCapture(str(save_path))
            is_valid = False
            if cap_test.isOpened():
                ret_test, frame_test = cap_test.read()
                if ret_test and frame_test is not None and frame_test.size > 0:
                    is_valid = True
            cap_test.release()

            if not is_valid:
                save_path.unlink()
                self.send_response(422)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": "Uploaded file is not a valid or decodable MP4 video"}).encode("utf-8"))
                return

            global current_source_key, current_source_path
            source_key = f"upload_{timestamp_str}"
            AVAILABLE_VIDEOS[source_key] = str(save_path)
            current_source_key = source_key
            current_source_path = str(save_path)

            if worker is not None:
                worker.switch_source(current_source_path)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "success": True,
                "source_key": source_key,
                "filename": clean_name
            }).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        return


def start_dashboard_server(host="0.0.0.0", port=8080):
    """Initializes adapter, background worker, and ThreadingHTTPServer."""
    global adapter, worker, server_instance, server_running

    logger.info("Initializing PerceptionAdapter for MineGuard Dashboard...")
    adapter = PerceptionAdapter(preferred_engine=PerceptionAdapter.ENGINE_UNIFIED)

    logger.info("Starting BackgroundVideoWorker on %s...", current_source_path)
    worker = BackgroundVideoWorker(adapter, current_source_path)
    worker.start()

    server_instance = ThreadingHTTPServer((host, port), DashboardHTTPRequestHandler)
    print("\n" + "=" * 65)
    print("MINEGUARD AI — ADVANCED MINING SAFETY PLATFORM ONLINE")
    print(f"Local Access: http://127.0.0.1:{port}")
    print(f"Active Engine: {adapter.active_engine_name}")
    print("Feature 3: Mine Fleet Coordination [ACTIVE]")
    print("Feature 1: Automatic Incident Recorder [ACTIVE]")
    print("=" * 65 + "\n")

    try:
        server_instance.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard server...")
        server_running = False
        if worker is not None:
            worker.stop()
        server_instance.server_close()


if __name__ == "__main__":
    start_dashboard_server()
