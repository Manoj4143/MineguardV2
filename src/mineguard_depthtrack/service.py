"""Perception Service and Adapter Layer for MineGuard Dashboard Integration.

Decouples dashboard HTTP handlers and MJPEG streaming from the underlying
perception engines (UnifiedMineGuardPerception and fallback MineGuardIntegratedSystem).
"""
import logging
import queue
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np
import torch

logger = logging.getLogger("MineGuardDashboardAdapter")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

MINEGUARD_DIR = Path("D:/MINI_GUARD_PROJECT/MineGuard-AI")
if str(MINEGUARD_DIR) not in sys.path:
    sys.path.insert(0, str(MINEGUARD_DIR))

# Import engines
try:
    from mineguard_depthtrack.unified_engine import UnifiedMineGuardPerception
except ImportError:
    UnifiedMineGuardPerception = None

try:
    from mineguard_core import MineGuardIntegratedSystem
except ImportError:
    MineGuardIntegratedSystem = None

# Integrated Feature Modules (Fleet, Incident Recorder)
from mineguard_depthtrack.fleet_manager import FleetManager
from mineguard_depthtrack.fleet_simulator import FleetSimulator
from mineguard_depthtrack.incident_recorder import AutomaticIncidentRecorder, IncidentEventType


class PerceptionAdapter:
    """Manages perception engine lifecycles, execution, and output normalization."""

    ENGINE_UNIFIED = "UnifiedMineGuardPerception"
    ENGINE_FALLBACK = "MineGuardIntegratedSystem"

    def __init__(self, preferred_engine: str = ENGINE_UNIFIED, device: Optional[str] = None):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.preferred_engine = preferred_engine
        self.active_engine_name = None
        self.engine_instance = None
        self.is_fallback_active = False
        self.initialization_error = None
        self._init_lock = threading.Lock()
        self._preview_lock = threading.Lock()
        self._last_raw_frame: Optional[np.ndarray] = None
        self._last_enhanced_frame: Optional[np.ndarray] = None

        # Modular Advanced Safety Platform Instances
        self.fleet_manager = FleetManager()
        self.fleet_simulator = FleetSimulator(self.fleet_manager)
        self.fleet_simulator.start()

        self.incident_recorder = AutomaticIncidentRecorder()

        self._initialize_engine(preferred_engine)

    def _initialize_engine(self, engine_choice: str) -> None:
        """Initializes the selected engine once with graceful fallback."""
        with self._init_lock:
            self.initialization_error = None
            if engine_choice == self.ENGINE_UNIFIED:
                if UnifiedMineGuardPerception is None:
                    err = "UnifiedMineGuardPerception module could not be imported"
                    logger.error(err)
                    self._init_fallback(err)
                    return

                try:
                    logger.info("Initializing UnifiedMineGuardPerception on %s...", self.device)
                    detector_path = "DepthTrack/assets/yolov8n.pt"
                    self.engine_instance = UnifiedMineGuardPerception(
                        detector_weights=detector_path,
                        device=self.device
                    )
                    self.active_engine_name = self.ENGINE_UNIFIED
                    self.is_fallback_active = False
                    logger.info("UnifiedMineGuardPerception initialized successfully.")
                except Exception as exc:
                    err = f"Failed to initialize UnifiedMineGuardPerception: {exc}"
                    logger.exception(err)
                    self._init_fallback(err)

            elif engine_choice == self.ENGINE_FALLBACK:
                self._init_fallback("Manual selection of original MineGuardIntegratedSystem")
            else:
                self._init_fallback(f"Unknown engine '{engine_choice}'")

    def _init_fallback(self, reason: str) -> None:
        """Safely initializes the original MineGuardIntegratedSystem fallback engine."""
        self.initialization_error = reason
        if MineGuardIntegratedSystem is None:
            logger.critical("Original MineGuardIntegratedSystem fallback is unavailable!")
            self.active_engine_name = "NONE"
            self.engine_instance = None
            self.is_fallback_active = True
            return

        try:
            logger.warning("Activating fallback engine (MineGuardIntegratedSystem). Reason: %s", reason)
            weights_local = MINEGUARD_DIR / "yolo11n.pt"
            if not weights_local.exists():
                weights_local = Path("DepthTrack/assets/yolo11n.pt")
            self.engine_instance = MineGuardIntegratedSystem(
                model_path=str(weights_local),
                frame_width=1280,
                frame_height=720,
                fps=24.0
            )
            self.active_engine_name = self.ENGINE_FALLBACK
            self.is_fallback_active = True
            logger.info("Fallback engine initialized successfully.")
        except Exception as exc:
            logger.critical("Fallback engine initialization failed: %s", exc)
            self.active_engine_name = "ERROR"
            self.engine_instance = None
            self.is_fallback_active = True

    def set_engine(self, engine_name: str) -> bool:
        """Switches the active engine cleanly."""
        if engine_name not in (self.ENGINE_UNIFIED, self.ENGINE_FALLBACK):
            logger.warning("Invalid engine name requested: %s", engine_name)
            return False

        if engine_name == self.active_engine_name and not self.is_fallback_active and getattr(self, "engine_instance", None) is not None:
            logger.info("Engine %s is already active. Skipping re-initialization.", engine_name)
            return True

        logger.info("Switching engine from %s to %s", self.active_engine_name, engine_name)
        self._initialize_engine(engine_name)
        return self.active_engine_name == engine_name

    def process_frame(self, frame: np.ndarray, frame_id: int) -> Tuple[np.ndarray, Dict[str, Any]]:
        """Processes a frame and returns standard (display_frame_bgr, telemetry_dict)."""
        if self.engine_instance is None:
            # Generate black placeholder frame with error overlay
            err_frame = np.zeros((540, 960, 3), dtype=np.uint8)
            cv2.putText(err_frame, "ENGINE ERROR: NO ACTIVE PERCEPTION ENGINE", (50, 270),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            telemetry = {
                "active_engine": self.active_engine_name or "ERROR",
                "is_fallback": self.is_fallback_active,
                "engine_error": self.initialization_error,
                "system_status": "OFFLINE",
                "pipeline_mode": "ERROR",
                "fog_condition": "UNKNOWN",
                "ambient_lux": 0.0,
                "road_status": "SYSTEM ERROR",
                "road_status_detail": self.initialization_error or "Engine unavailable",
                "road_status_class": "blocked",
                "highest_risk": "CRITICAL",
                "fps": 0.0,
                "latency_ms": 0.0,
                "active_vehicles_count": 0,
                "vehicles": [],
            }
            return err_frame, telemetry

        if self.active_engine_name == self.ENGINE_UNIFIED:
            out = self.engine_instance.process_frame(frame)
            comp = out["composite_frame"]
            telem = out["telemetry"]
            objs = out.get("objects", [])
            self._store_preview_frames(out.get("raw_frame", frame), out.get("enhanced_frame", frame))

            # Standardize vehicles list for dashboard UI
            vehicles = []
            for o in objs:
                vehicles.append({
                    "track_id": int(o["track_id"]),
                    "class_name": str(o.get("class_name", "VEHICLE")).upper(),
                    "confidence": float(o.get("confidence", 0.0)),
                    "bbox": [int(b) for b in o.get("bbox", [0, 0, 0, 0])],
                    "distance_m": float(o["distance_m"]) if o.get("distance_m") is not None else None,
                    "relative_depth": float(o.get("relative_depth", 0.0)),
                    "speed_kmh": float(o.get("closing_speed_kmh", 0.0)),
                    "ttc_s": float(o["ttc_seconds"]) if o.get("ttc_seconds") is not None else None,
                    "risk_tier": str(o.get("risk_tier", "SAFE")),
                })

            road_status_class = "clear"
            if telem.get("road_status") == "ROAD BLOCKED / HAZARD":
                road_status_class = "blocked"
            elif "WARNING" in telem.get("road_status", "") or "CAUTION" in telem.get("road_status", ""):
                road_status_class = "caution"

            normalized_telem = {
                "active_engine": self.ENGINE_UNIFIED,
                "is_fallback": False,
                "engine_error": None,
                "system_status": telem.get("system_status", "ONLINE"),
                "pipeline_mode": telem.get("pipeline_mode", "CLEAR_BYPASS"),
                "fog_condition": telem.get("fog_condition", "CLEAR"),
                "ambient_lux": float(telem.get("ambient_lux", 100.0)),
                "road_status": telem.get("road_status", "ROAD CLEAR"),
                "road_status_detail": telem.get("road_status_detail", "Path unobstructed."),
                "road_status_class": road_status_class,
                "highest_risk": telem.get("highest_risk", "SAFE"),
                "fps": float(telem.get("fps", 0.0)),
                "latency_ms": float(telem.get("latency_ms", 0.0)),
                "active_vehicles_count": len(vehicles),
                "vehicles": vehicles,
            }
            return comp, normalized_telem

        else:
            # Fallback MineGuardIntegratedSystem
            result = self.engine_instance.process_frame(frame, frame_id=frame_id)
            annotated = result["annotated_frame"]
            self._store_preview_frames(frame, annotated)
            vehicles = []
            for v in result.get("vehicles", []):
                vehicles.append({
                    "track_id": int(v["track_id"]),
                    "class_name": "VEHICLE",
                    "confidence": float(v.get("confidence", 0.0)),
                    "bbox": [int(b) for b in v.get("bbox", [0, 0, 0, 0])],
                    "distance_m": float(v["distance_m"]) if v.get("distance_m") is not None else None,
                    "relative_depth": None,
                    "speed_kmh": float(v.get("speed_kmh", 0.0)),
                    "ttc_s": float(v["ttc_s"]) if v.get("ttc_s") is not None else None,
                    "risk_tier": str(v.get("risk_tier", "SAFE")),
                })

            # Road clearance assessment
            min_dist = min([v["distance_m"] for v in vehicles if v["distance_m"] is not None], default=999.0)
            critical_vehicles = [v for v in vehicles if v["risk_tier"] == "CRITICAL"]
            caution_vehicles = [v for v in vehicles if v["risk_tier"] == "CAUTION"]

            if critical_vehicles or min_dist <= 15.0:
                road_status = "ROAD BLOCKED / HAZARD"
                road_detail = f"Immediate vehicle obstruction at {min_dist}m! Stop."
                road_class = "blocked"
            elif caution_vehicles or min_dist <= 35.0:
                road_status = "CAUTION — VEHICLE AHEAD"
                road_detail = f"Active vehicle crossing at {min_dist}m. Reduce speed."
                road_class = "caution"
            else:
                road_status = "ROAD CLEAR"
                road_detail = "Path is unobstructed."
                road_class = "clear"

            normalized_telem = {
                "active_engine": self.ENGINE_FALLBACK,
                "is_fallback": True,
                "engine_error": self.initialization_error,
                "system_status": "ONLINE (FALLBACK)",
                "pipeline_mode": str(result.get("pipeline_mode", "FALLBACK")),
                "fog_condition": str(result.get("fog_condition", "CLEAR")),
                "ambient_lux": float(result.get("ambient_lux", 100.0)),
                "road_status": road_status,
                "road_status_detail": road_detail,
                "road_status_class": road_class,
                "highest_risk": str(result.get("highest_risk", "SAFE")),
                "fps": float(result.get("fps", 0.0)),
                "latency_ms": float(result.get("latency_ms", 0.0)),
                "active_vehicles_count": len(vehicles),
                "vehicles": vehicles,
            }
            return annotated, normalized_telem

    def _store_preview_frames(self, raw_frame: Optional[np.ndarray], enhanced_frame: Optional[np.ndarray]) -> None:
        """Stores references to the latest raw and enhanced frames for on-demand difference preview."""
        lock = getattr(self, "_preview_lock", None)
        if lock is None:
            self._last_raw_frame = raw_frame
            self._last_enhanced_frame = enhanced_frame
            return
        with lock:
            self._last_raw_frame = raw_frame
            self._last_enhanced_frame = enhanced_frame

    @staticmethod
    def _enhance_fog_preview(raw_frame: np.ndarray) -> np.ndarray:
        """Applies strong, on-demand fog clearance (DCP + LAB CLAHE + mild unsharp) for clear visual comparison."""
        h, w = raw_frame.shape[:2]
        # Fast downsampled Dark Channel Prior haze removal
        scale = 0.5
        sw, sh = max(1, int(w * scale)), max(1, int(h * scale))
        small = cv2.resize(raw_frame, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0

        min_ch = np.min(small, axis=2)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11))
        dark = cv2.erode(min_ch, kernel)

        count = max(1, int(dark.size * 0.002))
        flat_dark = dark.reshape(-1)
        flat_img = small.reshape(-1, 3)
        idx = np.argpartition(flat_dark, -count)[-count:]
        atm = np.percentile(flat_img[idx], 80, axis=0)
        atm = np.clip(atm, 0.55, 1.0).astype(np.float32).reshape(1, 1, 3)

        norm = small / np.maximum(atm, 1e-3)
        norm_dark = cv2.erode(np.min(norm, axis=2), kernel)
        trans = np.clip(1.0 - 0.88 * norm_dark, 0.22, 1.0)
        trans = cv2.boxFilter(trans.astype(np.float32), cv2.CV_32F, (9, 9))

        recovered = (small - atm) / trans[:, :, None] + atm
        recovered = np.clip(recovered, 0.0, 1.0)
        blended = np.clip((0.88 * recovered + 0.12 * small) * 255.0, 0, 255).astype(np.uint8)
        dehazed = cv2.resize(blended, (w, h), interpolation=cv2.INTER_LINEAR)

        # Strong LAB CLAHE for road/vehicle contrast recovery
        lab = cv2.cvtColor(dehazed, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        l_clahe = cv2.createCLAHE(clipLimit=3.5, tileGridSize=(8, 8)).apply(l_ch)
        # Robust percentile stretch on luminance to remove residual gray veil
        lo, hi = np.percentile(l_clahe, (1.5, 99.0))
        if hi > lo + 5:
            l_stretch = np.clip((l_clahe.astype(np.float32) - lo) * (255.0 / (hi - lo)), 0, 255).astype(np.uint8)
            l_final = cv2.addWeighted(l_stretch, 0.70, l_clahe, 0.30, 0)
        else:
            l_final = l_clahe
        enhanced = cv2.cvtColor(cv2.merge((l_final, a_ch, b_ch)), cv2.COLOR_LAB2BGR)

        # Subtle unsharp mask for crisp edges
        blur = cv2.GaussianBlur(enhanced, (0, 0), 1.5)
        enhanced = cv2.addWeighted(enhanced, 1.35, blur, -0.35, 0)
        return enhanced

    def _get_preview_pair(self) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
        """Returns a thread-safe (raw_frame, strongly_enhanced_frame) pair."""
        lock = getattr(self, "_preview_lock", None)
        if lock is not None:
            with lock:
                raw = getattr(self, "_last_raw_frame", None)
                if raw is None or not isinstance(raw, np.ndarray) or raw.size == 0:
                    return None, None
                raw_copy = raw.copy()
        else:
            raw = getattr(self, "_last_raw_frame", None)
            if raw is None or not isinstance(raw, np.ndarray) or raw.size == 0:
                return None, None
            raw_copy = raw.copy()
        enhanced = self._enhance_fog_preview(raw_copy)
        return raw_copy, enhanced

    def get_preview_frame_jpeg(self, kind: str = "raw", jpeg_quality: int = 85) -> Optional[bytes]:
        """Encodes raw, strongly enhanced, or colorized absolute difference heatmap on demand."""
        raw, enhanced = self._get_preview_pair()
        if raw is None or enhanced is None:
            return None
        if kind == "raw":
            out = raw
        elif kind == "enhanced":
            out = enhanced
        elif kind == "diff":
            diff_gray = cv2.cvtColor(cv2.absdiff(enhanced, raw), cv2.COLOR_BGR2GRAY)
            # Amplify delta so cleared fog regions stand out unmistakably
            diff_amp = np.clip(diff_gray.astype(np.float32) * 3.0, 0, 255).astype(np.uint8)
            out = cv2.applyColorMap(diff_amp, cv2.COLORMAP_INFERNO)
        else:
            out = enhanced
        ok, buf = cv2.imencode(".jpg", out, [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality])
        return buf.tobytes() if ok and buf is not None else None

    def get_preview_metrics(self) -> Dict[str, Any]:
        """Computes quantitative before vs. after fog-clearance clarity metrics."""
        raw, enhanced = self._get_preview_pair()
        if raw is None or enhanced is None:
            return {"available": False}
        g_raw = cv2.cvtColor(raw, cv2.COLOR_BGR2GRAY)
        g_enh = cv2.cvtColor(enhanced, cv2.COLOR_BGR2GRAY)

        c_raw = float(np.std(g_raw))
        c_enh = float(np.std(g_enh))
        c_gain = ((c_enh - c_raw) / max(c_raw, 1e-6)) * 100.0

        s_raw = float(cv2.Laplacian(g_raw, cv2.CV_32F).var())
        s_enh = float(cv2.Laplacian(g_enh, cv2.CV_32F).var())
        s_gain = ((s_enh - s_raw) / max(s_raw, 1e-6)) * 100.0

        mean_delta = float(np.mean(cv2.absdiff(g_enh, g_raw)))
        return {
            "available": True,
            "contrast_before": round(c_raw, 1),
            "contrast_after": round(c_enh, 1),
            "contrast_gain_pct": round(c_gain, 1),
            "sharpness_before": round(s_raw, 1),
            "sharpness_after": round(s_enh, 1),
            "sharpness_gain_pct": round(s_gain, 1),
            "mean_pixel_delta": round(mean_delta, 1),
        }


class BackgroundVideoWorker:
    """Dedicated background worker that reads video frames, manages bounded buffer,

    invokes perception inference, and stores the latest JPEG frame and telemetry.
    """

    def __init__(self, perception_adapter: PerceptionAdapter, video_source: str, jpeg_quality: int = 70, target_fps: float = 24.0):
        self.adapter = perception_adapter
        self.video_source = str(video_source)
        self.jpeg_quality = jpeg_quality
        self.target_fps = target_fps
        self._target_interval = 1.0 / target_fps if target_fps > 0 else 0.0416

        self._lock = threading.Lock()
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None

        self._latest_jpeg: Optional[bytes] = None
        self._latest_telemetry: Dict[str, Any] = {}
        self._frame_id = 0
        self._dropped_frames = 0
        self._total_processed_frames = 0
        self._source_switch_requested = False
        self._new_source: Optional[str] = None
        self._cap: Optional[cv2.VideoCapture] = None
        self._is_camera = self._is_camera_source(self.video_source)
        self.live_fog_level: str = "none"  # "none", "light", "medium", "dense"

    @staticmethod
    def _is_camera_source(source: str) -> bool:
        return str(source).lower().startswith("camera:")

    @staticmethod
    def _open_capture(source: str) -> cv2.VideoCapture:
        if BackgroundVideoWorker._is_camera_source(source):
            try:
                cam_index = int(str(source).split(":", 1)[1])
            except (ValueError, IndexError):
                cam_index = 0
            cap = cv2.VideoCapture(cam_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap.release()
                cap = cv2.VideoCapture(cam_index)
            return cap
        return cv2.VideoCapture(str(source))

    @staticmethod
    def _apply_synthetic_fog(frame: np.ndarray, level: str) -> np.ndarray:
        """Applies realistic atmospheric fog simulation (little / medium / dense) for live camera testing."""
        params = {
            "light": (0.38, 222.0, 0),
            "medium": (0.85, 228.0, 3),
            "dense": (1.50, 235.0, 7),
        }
        if level not in params:
            return frame
        beta, atm_val, blur_k = params[level]
        h, w = frame.shape[:2]

        # Build smooth depth-like gradient (stronger fog toward upper/distant half of frame)
        y_grad = np.linspace(1.0, 0.35, h, dtype=np.float32)[:, None]
        depth_map = np.broadcast_to(y_grad, (h, w))
        transmission = np.exp(-beta * depth_map)[:, :, None]

        src = cv2.GaussianBlur(frame, (blur_k, blur_k), 0) if blur_k > 0 else frame
        fogged = src.astype(np.float32) * transmission + atm_val * (1.0 - transmission)
        return np.clip(fogged, 0, 255).astype(np.uint8)

    def set_live_fog(self, level: str) -> str:
        """Sets the simulated fog intensity for live camera input."""
        clean = str(level).strip().lower()
        if clean not in ("none", "light", "medium", "dense"):
            clean = "none"
        with self._lock:
            self.live_fog_level = clean
        logger.info("Live camera fog level set to: %s", clean)
        return clean

    def start(self) -> None:
        """Starts the worker thread."""
        if self._running:
            return
        self._running = True
        self._worker_thread = threading.Thread(target=self._run_loop, name="MineGuardInferenceWorker", daemon=True)
        self._worker_thread.start()
        logger.info("BackgroundVideoWorker started with source: %s", self.video_source)

    def stop(self, timeout: float = 3.0) -> None:
        """Stops the worker thread cleanly and releases video capture."""
        self._running = False
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=timeout)
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
        logger.info("BackgroundVideoWorker stopped.")

    def switch_source(self, new_source: str) -> None:
        """Requests switching the video source without terminating the thread."""
        with self._lock:
            self._new_source = str(new_source)
            self._source_switch_requested = True
            if not self._is_camera_source(self._new_source):
                self.live_fog_level = "none"
        logger.info("Source switch requested to: %s", new_source)

    def get_latest_data(self) -> Tuple[Optional[bytes], Dict[str, Any]]:
        """Returns thread-safe latest JPEG frame and telemetry copy."""
        with self._lock:
            return self._latest_jpeg, dict(self._latest_telemetry)

    def _run_loop(self) -> None:
        """Main worker loop."""
        self._cap = self._open_capture(self.video_source)
        self._frame_id = 0

        while self._running:
            t_loop_start = time.perf_counter()

            # Check source switch
            with self._lock:
                if self._source_switch_requested:
                    if self._cap is not None:
                        self._cap.release()
                    self.video_source = self._new_source
                    self._is_camera = self._is_camera_source(self.video_source)
                    self._cap = self._open_capture(self.video_source)
                    self._frame_id = 0
                    self._source_switch_requested = False
                    logger.info("Active video capture switched to: %s (camera=%s)", self.video_source, self._is_camera)
                fog_level = self.live_fog_level
                is_cam = self._is_camera

            if self._cap is None or not self._cap.isOpened():
                with self._lock:
                    self._latest_telemetry["system_status"] = "SOURCE ERROR"
                    self._latest_telemetry["road_status"] = "SOURCE ERROR"
                    self._latest_telemetry["road_status_detail"] = f"Failed to open video source: {self.video_source}"
                    self._latest_telemetry["road_status_class"] = "blocked"
                time.sleep(0.05)
                continue

            ret, frame = self._cap.read()
            if not ret or frame is None:
                if is_cam:
                    time.sleep(0.02)
                    continue
                # Loop video seamlessly at end-of-stream
                total_frames = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))
                if total_frames > 0:
                    self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    time.sleep(0.01)
                    continue
                else:
                    # Video source may have failed or closed
                    with self._lock:
                        self._latest_telemetry["system_status"] = "STREAM END"
                    time.sleep(0.05)
                    continue

            # Apply live synthetic fog simulation when camera mode is active
            if is_cam and fog_level != "none":
                frame = self._apply_synthetic_fog(frame, fog_level)

            self._frame_id += 1

            try:
                display_frame, telemetry = self.adapter.process_frame(frame, self._frame_id)

                # Validate display frame
                if not isinstance(display_frame, np.ndarray) or display_frame.size == 0:
                    logger.error("Invalid display frame returned from perception adapter")
                    continue

                # Encode to JPEG
                encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality]
                success, encoded_buf = cv2.imencode(".jpg", display_frame, encode_params)
                if not success or encoded_buf is None:
                    logger.error("Failed to encode frame to JPEG")
                    continue

                jpeg_bytes = encoded_buf.tobytes()

                # Add worker stats to telemetry
                telemetry["dropped_frames"] = self._dropped_frames
                telemetry["worker_frame_id"] = self._frame_id

                if getattr(self.adapter, "incident_recorder", None) is not None:
                    self.adapter.incident_recorder.add_frame(display_frame)

                # Automated Incident Triggers: trigger only on genuinely high or critical risks
                if getattr(self.adapter, "incident_recorder", None) is not None:
                    highest_risk = telemetry.get("highest_risk", "SAFE")
                    road_status = telemetry.get("road_status", "ROAD CLEAR")
                    min_dist = min([v["distance_m"] for v in telemetry.get("vehicles", []) if v.get("distance_m") is not None], default=999.0)
                    min_ttc = min([v["ttc_s"] for v in telemetry.get("vehicles", []) if v.get("ttc_s") is not None], default=999.0)

                    if highest_risk == "CRITICAL" and (min_dist <= 25.0 or min_ttc <= 3.0):
                        self.adapter.incident_recorder.trigger_incident(
                            event_type=IncidentEventType.CRITICAL_COLLISION_RISK,
                            severity="CRITICAL",
                            vehicle_id="MINE-TRUCK-001",
                            telemetry=telemetry,
                            description=f"Critical collision hazard: {telemetry.get('road_status_detail')}",
                            ttc=min_ttc if min_ttc < 999.0 else None,
                            distance_m=min_dist if min_dist < 999.0 else None
                        )
                    elif ("HAZARD" in road_status or "ROAD BLOCKED" in road_status) and min_dist <= 30.0:
                        self.adapter.incident_recorder.trigger_incident(
                            event_type=IncidentEventType.ROAD_HAZARD,
                            severity="HIGH",
                            vehicle_id="MINE-TRUCK-001",
                            telemetry=telemetry,
                            description=f"Road hazard obstruction: {telemetry.get('road_status_detail')}",
                            distance_m=min_dist if min_dist < 999.0 else None
                        )

                with self._lock:
                    self._latest_jpeg = jpeg_bytes
                    self._latest_telemetry = telemetry
                    self._total_processed_frames += 1

            except Exception as exc:
                logger.exception("Error in worker frame processing: %s", exc)
                time.sleep(0.02)

            # Balanced pacing control: sleep remainder of frame budget to keep CPU/GPU cool
            t_elapsed = time.perf_counter() - t_loop_start
            sleep_time = max(0.005, self._target_interval - t_elapsed)
            time.sleep(sleep_time)

        if self._cap is not None:
            self._cap.release()
            self._cap = None
