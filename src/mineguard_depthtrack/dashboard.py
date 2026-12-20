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

HTML_DASHBOARD = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MineGuard AI — Mine Vehicle Safety & Road Clearance Dashboard</title>
    <style>
        :root {
            --bg-base: #0c1017;
            --bg-card: rgba(22, 27, 34, 0.90);
            --border: #30363d;
            --text-main: #f0f6fc;
            --text-dim: #8b949e;
            --accent-blue: #58a6ff;
            --safe-green: #3fb950;
            --caution-yellow: #d29922;
            --hazard-red: #f85149;
            --purple: #bc8cff;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
        body { background-color: var(--bg-base); color: var(--text-main); padding: 18px; line-height: 1.4; }
        header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 14px; margin-bottom: 16px; }
        .logo-group { display: flex; align-items: center; gap: 12px; }
        .logo-badge { background: linear-gradient(135deg, #1f6feb, #238636); padding: 6px 12px; border-radius: 6px; font-weight: bold; font-size: 15px; }
        h1 { font-size: 20px; font-weight: 600; }
        .status-pill { display: flex; align-items: center; gap: 8px; background: var(--bg-card); border: 1px solid var(--border); padding: 6px 14px; border-radius: 20px; font-size: 13px; }
        .pulse-dot { width: 9px; height: 9px; background: var(--safe-green); border-radius: 50%; box-shadow: 0 0 8px var(--safe-green); }

        /* Road Clearance & Alert Banner */
        #road-clearance-bar {
            padding: 14px 20px;
            border-radius: 8px;
            margin-bottom: 16px;
            font-weight: 700;
            font-size: 16px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            transition: all 0.3s ease;
        }
        .road-clear { background: rgba(63, 185, 80, 0.18); border: 2px solid var(--safe-green); color: var(--safe-green); }
        .road-caution { background: rgba(210, 153, 34, 0.22); border: 2px solid var(--caution-yellow); color: var(--caution-yellow); }
        .road-blocked { background: rgba(248, 81, 73, 0.28); border: 2px solid var(--hazard-red); color: var(--hazard-red); animation: blink-border 0.9s infinite alternate; }
        @keyframes blink-border { from { box-shadow: 0 0 4px var(--hazard-red); } to { box-shadow: 0 0 20px var(--hazard-red); } }

        /* Controls bar */
        .controls-bar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 16px; background: var(--bg-card); padding: 12px 16px; border-radius: 8px; border: 1px solid var(--border); }
        select, button, input { background: #161b22; color: #fff; border: 1px solid var(--border); padding: 8px 14px; border-radius: 6px; font-size: 13px; cursor: pointer; }
        button:hover { background: #1f242c; border-color: var(--accent-blue); }
        .upload-btn { background: #238636; border-color: #2ea043; font-weight: bold; }
        .engine-badge { font-weight: bold; padding: 4px 10px; border-radius: 4px; font-size: 12px; border: 1px solid var(--border); }
        .engine-badge-unified { background: rgba(31, 111, 235, 0.2); color: var(--accent-blue); border-color: var(--accent-blue); }
        .engine-badge-fallback { background: rgba(210, 153, 34, 0.2); color: var(--caution-yellow); border-color: var(--caution-yellow); }

        /* Primary Live Grid */
        .dashboard-grid { display: grid; grid-template-columns: 2fr 1fr; gap: 18px; margin-bottom: 24px; }
        .card { background: var(--bg-card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
        .card-title { font-size: 14px; color: var(--text-dim); text-transform: uppercase; font-weight: 600; letter-spacing: 0.5px; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }

        /* Expanded Live Video Container */
        .video-container { position: relative; border-radius: 8px; overflow: hidden; background: #000; border: 1px solid var(--border); min-height: 480px; width: 100%; display: flex; align-items: center; justify-content: center; }
        .video-container img { width: 100%; height: auto; display: block; object-fit: contain; }

        /* Metrics */
        .stats-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-bottom: 16px; }
        .stat-box { background: rgba(13, 17, 23, 0.7); border: 1px solid var(--border); border-radius: 8px; padding: 12px; }
        .stat-label { font-size: 12px; color: var(--text-dim); margin-bottom: 4px; }
        .stat-val { font-size: 18px; font-weight: 700; color: var(--accent-blue); }

        table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
        th { text-align: left; color: var(--text-dim); padding: 8px 6px; border-bottom: 1px solid var(--border); font-weight: 500; }
        td { padding: 8px 6px; border-bottom: 1px solid rgba(48, 54, 61, 0.5); }
        .tier-badge { padding: 3px 8px; border-radius: 4px; font-size: 11px; font-weight: bold; }
        .badge-SAFE { background: rgba(63, 185, 80, 0.2); color: var(--safe-green); }
        .badge-CAUTION { background: rgba(210, 153, 34, 0.25); color: var(--caution-yellow); }
        .badge-CRITICAL { background: rgba(248, 81, 73, 0.3); color: var(--hazard-red); }
        .badge-SIM { background: rgba(188, 140, 255, 0.2); color: var(--purple); border: 1px solid rgba(188, 140, 255, 0.4); }

        /* Full-Width Stacked Section Layout */
        .feature-section {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 24px;
        }
        .section-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--border);
            padding-bottom: 12px;
            margin-bottom: 16px;
        }
        .section-title {
            font-size: 16px;
            font-weight: 700;
            letter-spacing: 0.5px;
            color: var(--accent-blue);
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .section-subtitle {
            font-size: 12px;
            color: var(--text-dim);
            font-weight: normal;
        }

        .summary-card-row {
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 14px;
            margin-bottom: 18px;
        }

        /* Evidence Preview Frame */
        .evidence-preview-container {
            display: flex;
            gap: 18px;
            align-items: flex-start;
        }
        .evidence-img-box {
            width: 320px;
            min-height: 180px;
            background: #000;
            border: 1px solid var(--border);
            border-radius: 6px;
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
        }
        .evidence-img-box img {
            width: 100%;
            height: auto;
            display: block;
        }

        /* Video Modal Player */
        .modal-overlay {
            display: none;
            position: fixed;
            top: 0; left: 0; width: 100%; height: 100%;
            background: rgba(0, 0, 0, 0.85);
            z-index: 1000;
            align-items: center;
            justify-content: center;
        }
        .modal-content {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 20px;
            max-width: 800px;
            width: 90%;
        }
    </style>
</head>
<body>
    <header>
        <div class="logo-group">
            <div class="logo-badge">MINEGUARD AI</div>
            <h1>Mine Vehicle Safety & Real-Time Road Clearance Center</h1>
        </div>
        <div class="status-pill">
            <div class="pulse-dot" id="header-pulse"></div>
            <span id="pipeline-status">Perception Engine Active (GPU RTX 3050)</span>
        </div>
    </header>

    <!-- Source Selector & Engine Selector -->
    <div class="controls-bar">
        <label style="font-size: 13px; color: var(--text-dim);">Video Source:</label>
        <select id="source-select" onchange="changeVideoSource()">
            <optgroup label="Real Mining Testing (Group B)">
                <option value="real_fog_user" selected>Real Mining: Foggy Haul Road (video_fog.mp4)</option>
                <option value="real_mine_truck">Real Mining: Main Haul Truck Road</option>
                <option value="real_clear_clean">Real Mining: Clear Haul Road (GT Baseline)</option>
                <option value="real_light_fog">Real Mining: Light Fog Road (Koschmieder beta=0.35)</option>
                <option value="real_medium_fog">Real Mining: Medium Fog Road (Koschmieder beta=0.75)</option>
                <option value="real_dense_fog">Real Mining: Dense Fog Road (Koschmieder beta=1.30)</option>
                <option value="real_quarry">Real Mining: Dusty Quarry Haul Truck</option>
                <option value="real_night">Real Mining: Night Haul Road (Headlights Active)</option>
            </optgroup>
            <optgroup label="Synthetic Testing (Group A)">
                <option value="synthetic_clear">Synthetic: Clear Ground Road</option>
                <option value="synthetic_light_fog">Synthetic: Light Fog Simulation</option>
                <option value="synthetic_dense_fog">Synthetic: Dense Fog Simulation</option>
                <option value="synthetic_night">Synthetic: Night Pit Road</option>
                <option value="synthetic_sample">Synthetic: Sample Pit Test Pattern</option>
            </optgroup>
        </select>
        <button onclick="document.getElementById('video-upload').click()" class="upload-btn">+ Upload Custom Video (.mp4)</button>
        <input type="file" id="video-upload" accept="video/mp4,video/*" style="display: none;" onchange="uploadCustomVideo(this)">

        <button id="live-camera-btn" onclick="toggleLiveCamera()" style="display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; font-size: 13px; font-weight: 600; color: #f0f6fc; background: rgba(88, 166, 255, 0.16); border: 1px solid rgba(88, 166, 255, 0.5); border-radius: 6px; cursor: pointer;">
            <span id="live-cam-icon">📷</span>
            <span id="live-cam-label">Live Camera</span>
        </button>

        <div id="live-fog-controls" style="display: none; align-items: center; gap: 6px; padding: 4px 10px; background: rgba(13, 17, 23, 0.85); border: 1px solid var(--border); border-radius: 6px;">
            <span style="font-size: 12px; color: var(--text-dim);">Fog:</span>
            <button type="button" class="fog-btn" data-fog="none" onclick="setLiveFog('none')" style="padding: 4px 8px; font-size: 11px; font-weight: 600; border-radius: 4px; cursor: pointer; background: rgba(63,185,80,0.22); border: 1px solid #3fb950; color: #f0f6fc;">Clear</button>
            <button type="button" class="fog-btn" data-fog="light" onclick="setLiveFog('light')" style="padding: 4px 8px; font-size: 11px; font-weight: 600; border-radius: 4px; cursor: pointer; background: transparent; border: 1px solid var(--border); color: var(--text-dim);">Little</button>
            <button type="button" class="fog-btn" data-fog="medium" onclick="setLiveFog('medium')" style="padding: 4px 8px; font-size: 11px; font-weight: 600; border-radius: 4px; cursor: pointer; background: transparent; border: 1px solid var(--border); color: var(--text-dim);">Medium</button>
            <button type="button" class="fog-btn" data-fog="dense" onclick="setLiveFog('dense')" style="padding: 4px 8px; font-size: 11px; font-weight: 600; border-radius: 4px; cursor: pointer; background: transparent; border: 1px solid var(--border); color: var(--text-dim);">Dense</button>
        </div>

        <label style="font-size: 13px; color: var(--text-dim); margin-left: 12px;">Active Engine:</label>
        <select id="engine-select" onchange="changeEngine()">
            <option value="UnifiedMineGuardPerception" selected>Unified DepthTrack (Depth+BEV+Safety)</option>
            <option value="MineGuardIntegratedSystem">Original MineGuard Baseline (Fallback)</option>
        </select>
        <span id="engine-status-badge" class="engine-badge engine-badge-unified">Unified DepthTrack</span>

        <span id="upload-status" style="font-size: 12px; color: var(--accent-blue); margin-left: auto;">Ready</span>
    </div>

    <!-- Prominent Road Clearance Banner -->
    <div id="road-clearance-bar" class="road-clear">
        <div style="display: flex; align-items: center; gap: 12px;">
            <span id="road-status-tag" style="padding: 4px 10px; border-radius: 4px; background: rgba(0,0,0,0.35);">ROAD CLEAR</span>
            <span id="road-banner-text">Path is unobstructed. No vehicles or hazards detected in roadway.</span>
        </div>
        <span id="banner-fps" style="font-size: 14px; opacity: 0.95;">FPS: --</span>
    </div>

    <!-- EXPANDED LIVE AI VISION STREAM & TELEMETRY GRID -->
    <div class="dashboard-grid">
        <div class="card">
            <div class="card-title">
                <span>Live AI Vision & 3D Bird's-Eye View (BEV) Stream</span>
                <div style="display: flex; align-items: center; gap: 10px;">
                    <span style="font-size: 11px; color: var(--safe-green); font-weight: normal;">DUAL-PANE 3D POINT CLOUD FUSED</span>
                    <button onclick="openDifferencePreview()" style="padding: 4px 10px; font-size: 11px; font-weight: 600; color: #58a6ff; background: rgba(88, 166, 255, 0.14); border: 1px solid rgba(88, 166, 255, 0.45); border-radius: 6px; cursor: pointer; text-transform: none; letter-spacing: 0;">Preview Difference</button>
                </div>
            </div>
            <div class="video-container">
                <img id="stream-img" src="/stream.mjpg" alt="MineGuard Live AI Feed">
            </div>
        </div>

        <div class="card">
            <div class="card-title">Atmospheric & Road Intelligence</div>
            <div class="stats-grid">
                <div class="stat-box">
                    <div class="stat-label">Road Clearance</div>
                    <div class="stat-val" id="metric-road-status" style="color: var(--safe-green);">Checking...</div>
                </div>
                <div class="stat-box">
                    <div class="stat-label">Atmosphere / Fog</div>
                    <div class="stat-val" id="metric-fog">--</div>
                </div>
                <div class="stat-box">
                    <div class="stat-label">Pipeline Mode</div>
                    <div class="stat-val" id="metric-mode" style="font-size: 15px;">--</div>
                </div>
                <div class="stat-box">
                    <div class="stat-label">Pipeline Latency</div>
                    <div class="stat-val" id="metric-latency">-- ms</div>
                </div>
                <div class="stat-box">
                    <div class="stat-label">Worker Frame ID</div>
                    <div class="stat-val" id="metric-frame-id" style="font-size: 15px;">--</div>
                </div>
                <div class="stat-box">
                    <div class="stat-label">Active Obstacles</div>
                    <div class="stat-val" id="metric-obstacles-count" style="font-size: 15px;">0</div>
                </div>
            </div>

            <div class="card-title" style="margin-top: 14px;">Active Tracked Obstacles & Collision Proximity</div>
            <table>
                <thead>
                    <tr>
                        <th>Object / ID</th>
                        <th>Distance (rel)</th>
                        <th>Speed</th>
                        <th>TTC</th>
                        <th>Risk State</th>
                    </tr>
                </thead>
                <tbody id="vehicle-tbody">
                    <tr><td colspan="5" style="text-align: center; color: var(--text-dim);">Connecting to telemetry feed...</td></tr>
                </tbody>
            </table>
        </div>
    </div>

    <!-- FEATURE 1: AUTOMATIC INCIDENT RECORDER -->
    <section class="feature-section" id="section-incident-recorder">
        <div class="section-header">
            <div>
                <div class="section-title">
                    <span>AUTOMATIC INCIDENT RECORDER</span>
                    <span class="tier-badge badge-SAFE" style="font-size: 11px;">EVIDENCE SNAPSHOT VAULT ONLINE</span>
                </div>
                <div class="section-subtitle">Automated Triggering on Collision Risks, Hard Near-Misses, Instantaneous Evidence Snapshots & Audit Vault</div>
            </div>
            <div style="display: flex; align-items: center; gap: 12px;">
                <div style="font-size: 12px; color: var(--text-dim);" id="recorder-disk-status">Storage: data/incidents</div>
                <button onclick="resetIncidentHistory()" style="padding: 6px 12px; font-size: 12px; font-weight: 600; color: #ff7b72; background: rgba(248, 81, 73, 0.12); border: 1px solid rgba(248, 81, 73, 0.45); border-radius: 6px; cursor: pointer;">Reset History</button>
            </div>
        </div>

        <div class="summary-card-row">
            <div class="stat-box">
                <div class="stat-label">Total Incidents</div>
                <div class="stat-val" id="inc-total-count">0</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Critical Collision Risks</div>
                <div class="stat-val" id="inc-critical-count" style="color: var(--hazard-red);">0</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Near-Miss Events</div>
                <div class="stat-val" id="inc-near-miss-count" style="color: var(--caution-yellow);">0</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Road Obstructions</div>
                <div class="stat-val" id="inc-hazard-count">0</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Today's Incidents</div>
                <div class="stat-val" id="inc-today-count" style="color: var(--accent-blue);">0</div>
            </div>
        </div>

        <div class="card-title">Recorded Incident Event Log & Evidence Snapshots</div>
        <table>
            <thead>
                <tr>
                    <th>Incident ID</th>
                    <th>Event Type</th>
                    <th>Severity</th>
                    <th>Time</th>
                    <th>Vehicle</th>
                    <th>TTC / Dist</th>
                    <th>Description</th>
                    <th>Incident Snapshot</th>
                </tr>
            </thead>
            <tbody id="incidents-tbody">
                <tr><td colspan="8" style="text-align: center; color: var(--safe-green);">No incident events recorded</td></tr>
            </tbody>
        </table>
    </section>

    <!-- Before / After Difference Preview Modal -->
    <div class="modal-overlay" id="diff-preview-modal">
        <div class="modal-content" style="max-width: 1320px; width: 96%;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
                <div style="display: flex; align-items: center; gap: 10px;">
                    <h3 style="font-size: 16px;">Fog Clearance & Enhancement Difference Preview</h3>
                    <span id="diff-mode-badge" class="tier-badge badge-SAFE" style="font-size: 11px;">DCP + CLAHE</span>
                </div>
                <button onclick="closeDifferencePreview()" style="padding: 4px 10px; cursor: pointer;">Close ✕</button>
            </div>
            <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 12px;">
                <div class="stat-box" style="padding: 8px 12px;">
                    <div class="stat-label">Contrast (RMS) Gain</div>
                    <div class="stat-val" id="diff-contrast-stat" style="font-size: 15px;">--</div>
                </div>
                <div class="stat-box" style="padding: 8px 12px;">
                    <div class="stat-label">Edge Sharpness Gain</div>
                    <div class="stat-val" id="diff-sharpness-stat" style="font-size: 15px;">--</div>
                </div>
                <div class="stat-box" style="padding: 8px 12px;">
                    <div class="stat-label">Mean Pixel Enhancement Δ</div>
                    <div class="stat-val" id="diff-delta-stat" style="font-size: 15px;">--</div>
                </div>
            </div>
            <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px;">
                <div>
                    <div style="font-size: 12px; color: var(--text-dim); margin-bottom: 6px; font-weight: 600;">BEFORE — Original Raw Frame</div>
                    <div style="background: #000; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; display: flex; justify-content: center; align-items: center; min-height: 260px;">
                        <img id="diff-raw-img" src="" alt="Original Frame" style="width: 100%; height: auto; object-fit: contain;">
                    </div>
                </div>
                <div>
                    <div style="font-size: 12px; color: var(--safe-green); margin-bottom: 6px; font-weight: 600;">AFTER — Strong Fog Cleared (DCP + CLAHE)</div>
                    <div style="background: #000; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; display: flex; justify-content: center; align-items: center; min-height: 260px;">
                        <img id="diff-enhanced-img" src="" alt="Enhanced Frame" style="width: 100%; height: auto; object-fit: contain;">
                    </div>
                </div>
                <div>
                    <div style="font-size: 12px; color: #f0883e; margin-bottom: 6px; font-weight: 600;">DIFFERENCE HEATMAP (3× Amplified)</div>
                    <div style="background: #000; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; display: flex; justify-content: center; align-items: center; min-height: 260px;">
                        <img id="diff-heatmap-img" src="" alt="Difference Heatmap" style="width: 100%; height: auto; object-fit: contain;">
                    </div>
                </div>
            </div>
            <div id="diff-preview-meta" style="font-size: 12px; color: var(--text-dim); margin-top: 10px;">Live comparison refreshes while open. Brighter areas in the heatmap show stronger haze removal and edge recovery.</div>
        </div>
    </div>

    <!-- Incident Snapshot Modal -->
    <div class="modal-overlay" id="snapshot-modal">
        <div class="modal-content" style="max-width: 820px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
                <h3 id="snapshot-modal-title" style="font-size: 16px;">Incident Snapshot Review</h3>
                <button onclick="closeSnapshotModal()" style="padding: 4px 10px;">Close ✕</button>
            </div>
            <div style="background: #000; border-radius: 6px; overflow: hidden; display: flex; justify-content: center; align-items: center; min-height: 380px;">
                <img id="snapshot-modal-img" src="" alt="Incident Snapshot" style="max-width: 100%; max-height: 520px; object-fit: contain;">
            </div>
            <div id="snapshot-modal-meta" style="font-size: 12px; color: var(--text-dim); margin-top: 10px; line-height: 1.5;"></div>
        </div>
    </div>

    <script>
        // Telemetry Update Loop
        async function updateTelemetry() {
            try {
                const res = await fetch('/api/telemetry?t=' + Date.now());
                if (!res.ok) return;
                const data = await res.json();

                // Road Clearance Banner
                const roadBar = document.getElementById('road-clearance-bar');
                const roadTag = document.getElementById('road-status-tag');
                const roadText = document.getElementById('road-banner-text');

                roadBar.className = 'road-' + (data.road_status_class || 'clear');
                roadTag.innerText = data.road_status || 'ROAD CLEAR';
                roadText.innerText = data.road_status_detail || '';

                // Stats Cards
                const statusBox = document.getElementById('metric-road-status');
                statusBox.innerText = data.road_status || '--';
                if (data.road_status_class === 'blocked') statusBox.style.color = 'var(--hazard-red)';
                else if (data.road_status_class === 'caution') statusBox.style.color = 'var(--caution-yellow)';
                else statusBox.style.color = 'var(--safe-green)';

                document.getElementById('metric-fog').innerText = (data.fog_condition !== undefined && data.fog_condition !== null) ? data.fog_condition : '--';
                document.getElementById('metric-mode').innerText = (data.pipeline_mode !== undefined && data.pipeline_mode !== null) ? data.pipeline_mode : '--';
                document.getElementById('metric-latency').innerText = (data.latency_ms !== undefined && data.latency_ms !== null) ? data.latency_ms.toFixed(1) + ' ms' : '--';
                document.getElementById('banner-fps').innerText = 'FPS: ' + ((data.fps !== undefined && data.fps !== null) ? data.fps.toFixed(1) : '--');
                document.getElementById('metric-frame-id').innerText = (data.worker_frame_id !== undefined && data.worker_frame_id !== null) ? '#' + data.worker_frame_id : '--';
                document.getElementById('metric-obstacles-count').innerText = (data.active_vehicles_count !== undefined && data.active_vehicles_count !== null) ? data.active_vehicles_count : '0';

                // Engine Badge Sync
                const badge = document.getElementById('engine-status-badge');
                if (data.active_engine === 'UnifiedMineGuardPerception') {
                    badge.className = 'engine-badge engine-badge-unified';
                    badge.innerText = 'Unified DepthTrack';
                } else if (data.active_engine === 'MineGuardIntegratedSystem') {
                    badge.className = 'engine-badge engine-badge-fallback';
                    badge.innerText = 'Fallback Baseline';
                } else {
                    badge.className = 'engine-badge';
                    badge.innerText = data.active_engine || 'UNKNOWN';
                }

                // Vehicle Obstacle Table
                const tbody = document.getElementById('vehicle-tbody');
                if (!data.vehicles || data.vehicles.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; color: var(--safe-green);">Road is clear — No obstacles detected</td></tr>';
                } else {
                    let html = '';
                    for (const v of data.vehicles) {
                        const ttcText = (v.ttc_s !== null && v.ttc_s !== undefined) ? v.ttc_s + 's' : '--';
                        const distText = (v.distance_m !== null && v.distance_m !== undefined) ? v.distance_m + 'm' : '--';
                        const speedText = (v.speed_kmh !== null && v.speed_kmh !== undefined) ? v.speed_kmh + ' km/h' : '--';
                        const riskTier = v.risk_tier || 'UNKNOWN';
                        html += `<tr>
                            <td><b>${v.class_name ? v.class_name : 'VEHICLE'} #${v.track_id}</b></td>
                            <td>${distText}</td>
                            <td>${speedText}</td>
                            <td>${ttcText}</td>
                            <td><span class="tier-badge badge-${riskTier}">${riskTier}</span></td>
                        </tr>`;
                    }
                    tbody.innerHTML = html;
                }
            } catch (err) {
                console.error("Telemetry error:", err);
            }
        }

        // Feature 1: Automatic Incident Recorder Poller
        async function updateIncidents() {
            try {
                const [sumRes, listRes] = await Promise.all([
                    fetch('/api/incidents/summary?t=' + Date.now()),
                    fetch('/api/incidents/list?t=' + Date.now())
                ]);

                if (sumRes.ok) {
                    const s = await sumRes.json();
                    document.getElementById('inc-total-count').innerText = s.total_incidents;
                    document.getElementById('inc-critical-count').innerText = s.critical_incidents;
                    document.getElementById('inc-near-miss-count').innerText = s.near_misses;
                    document.getElementById('inc-hazard-count').innerText = s.road_hazard_incidents;
                    document.getElementById('inc-today-count').innerText = s.today_incidents;
                }

                if (listRes.ok) {
                    const list = await listRes.json();
                    const tbody = document.getElementById('incidents-tbody');
                    if (!list || list.length === 0) {
                        tbody.innerHTML = '<tr><td colspan="8" style="text-align: center; color: var(--safe-green);">No incident events recorded</td></tr>';
                    } else {
                        let html = '';
                        for (const inc of list) {
                            const sevClass = inc.severity === 'CRITICAL' ? 'badge-CRITICAL' : 'badge-CAUTION';
                            const timeStr = new Date(inc.timestamp * 1000).toLocaleTimeString();
                            const ttcDist = `${inc.ttc_seconds ? inc.ttc_seconds.toFixed(1) + 's' : '--'} / ${inc.distance_m ? inc.distance_m.toFixed(1) + 'm' : '--'}`;
                            html += `<tr>
                                <td><b>${inc.incident_id}</b></td>
                                <td>${inc.event_type}</td>
                                <td><span class="tier-badge ${sevClass}">${inc.severity}</span></td>
                                <td>${timeStr}</td>
                                <td>${inc.vehicle_id}</td>
                                <td>${ttcDist}</td>
                                <td>${inc.description || '--'}</td>
                                <td><button onclick="previewIncidentSnapshot('${inc.incident_id}', '${encodeURIComponent(inc.video_path || '')}', '${inc.event_type}', '${inc.description || ''}')" style="padding: 4px 10px; font-size: 11px; background: #238636; border-color: #2ea043; font-weight: bold;">📷 View Snapshot</button></td>
                            </tr>`;
                        }
                        tbody.innerHTML = html;
                    }
                }
            } catch (e) {
                console.error("Incident recorder error:", e);
            }
        }

        function previewIncidentSnapshot(incId, encodedPath, eventType, description) {
            const path = decodeURIComponent(encodedPath);
            const modal = document.getElementById('snapshot-modal');
            const img = document.getElementById('snapshot-modal-img');
            const title = document.getElementById('snapshot-modal-title');
            const meta = document.getElementById('snapshot-modal-meta');

            title.innerText = "Incident Evidence Snapshot — " + incId;
            img.src = "/api/incidents/snapshot?id=" + encodeURIComponent(incId) + "&path=" + encodeURIComponent(path);
            meta.innerHTML = `<b>Event:</b> ${eventType} | <b>Incident Vault ID:</b> ${incId}<br><b>Details:</b> ${description || 'Automated safety trigger snapshot captured.'}`;
            modal.style.display = 'flex';
        }

        function closeSnapshotModal() {
            const img = document.getElementById('snapshot-modal-img');
            img.src = "";
            document.getElementById('snapshot-modal').style.display = 'none';
        }

        let diffPreviewTimer = null;

        async function refreshDifferencePreview() {
            const ts = Date.now();
            document.getElementById('diff-raw-img').src = '/api/preview/raw?t=' + ts;
            document.getElementById('diff-enhanced-img').src = '/api/preview/enhanced?t=' + ts;
            document.getElementById('diff-heatmap-img').src = '/api/preview/diff?t=' + ts;
            const mode = document.getElementById('metric-mode').innerText || '--';
            const fog = document.getElementById('metric-fog').innerText || '--';
            document.getElementById('diff-mode-badge').innerText = mode + ' + DCP';
            try {
                const res = await fetch('/api/preview/stats?t=' + ts);
                if (res.ok) {
                    const m = await res.json();
                    if (m.available) {
                        const cSign = m.contrast_gain_pct >= 0 ? '+' : '';
                        const sSign = m.sharpness_gain_pct >= 0 ? '+' : '';
                        document.getElementById('diff-contrast-stat').innerText = `${m.contrast_before} → ${m.contrast_after} (${cSign}${m.contrast_gain_pct}%)`;
                        document.getElementById('diff-sharpness-stat').innerText = `${m.sharpness_before} → ${m.sharpness_after} (${sSign}${m.sharpness_gain_pct}%)`;
                        document.getElementById('diff-delta-stat').innerText = `${m.mean_pixel_delta} / 255`;
                    }
                }
            } catch (e) {
                console.error("Preview stats error:", e);
            }
            document.getElementById('diff-preview-meta').innerHTML =
                `<b>Active Mode:</b> ${mode} &nbsp;|&nbsp; <b>Condition:</b> ${fog} &nbsp;|&nbsp; <b>Enhancement:</b> Dark Channel Prior (DCP) dehazing + LAB CLAHE + contrast stretch + unsharp mask.`;
        }

        function openDifferencePreview() {
            document.getElementById('diff-preview-modal').style.display = 'flex';
            refreshDifferencePreview();
            if (diffPreviewTimer) clearInterval(diffPreviewTimer);
            diffPreviewTimer = setInterval(refreshDifferencePreview, 600);
        }

        function closeDifferencePreview() {
            if (diffPreviewTimer) {
                clearInterval(diffPreviewTimer);
                diffPreviewTimer = null;
            }
            document.getElementById('diff-raw-img').src = '';
            document.getElementById('diff-enhanced-img').src = '';
            document.getElementById('diff-heatmap-img').src = '';
            document.getElementById('diff-preview-modal').style.display = 'none';
        }

        async function resetIncidentHistory() {
            if (!confirm("Clear all Automatic Incident Recorder history, logs, and saved snapshots/videos?")) return;
            try {
                const res = await fetch('/api/incidents/reset', { method: 'POST' });
                if (res.ok) {
                    closeSnapshotModal();
                    await updateIncidents();
                } else {
                    alert('Failed to reset incident history.');
                }
            } catch (err) {
                console.error("Reset incident history error:", err);
                alert('Error resetting incident history.');
            }
        }

        let isLiveCameraActive = false;

        function updateLiveCameraUI(active) {
            isLiveCameraActive = active;
            const btn = document.getElementById('live-camera-btn');
            const label = document.getElementById('live-cam-label');
            const icon = document.getElementById('live-cam-icon');
            const fogControls = document.getElementById('live-fog-controls');
            if (active) {
                btn.style.background = 'rgba(248, 81, 73, 0.25)';
                btn.style.borderColor = '#f85149';
                icon.innerText = '🔴';
                label.innerText = 'Stop Camera';
                fogControls.style.display = 'inline-flex';
            } else {
                btn.style.background = 'rgba(88, 166, 255, 0.16)';
                btn.style.borderColor = 'rgba(88, 166, 255, 0.5)';
                icon.innerText = '📷';
                label.innerText = 'Live Camera';
                fogControls.style.display = 'none';
            }
        }

        function highlightFogButton(level) {
            const buttons = document.querySelectorAll('.fog-btn');
            const activeColors = {
                none: ['rgba(63,185,80,0.22)', '#3fb950'],
                light: ['rgba(88,166,255,0.25)', '#58a6ff'],
                medium: ['rgba(210,153,34,0.28)', '#d29922'],
                dense: ['rgba(248,81,73,0.30)', '#f85149']
            };
            buttons.forEach(b => {
                if (b.dataset.fog === level) {
                    const [bg, border] = activeColors[level] || activeColors.none;
                    b.style.background = bg;
                    b.style.borderColor = border;
                    b.style.color = '#f0f6fc';
                } else {
                    b.style.background = 'transparent';
                    b.style.borderColor = 'var(--border)';
                    b.style.color = 'var(--text-dim)';
                }
            });
        }

        async function toggleLiveCamera() {
            if (!isLiveCameraActive) {
                const res = await fetch('/api/set_source?source=live_camera');
                const data = await res.json();
                if (data.success) {
                    updateLiveCameraUI(true);
                    highlightFogButton('none');
                    document.getElementById('upload-status').innerText = 'Live Camera Active (select Fog level)';
                } else {
                    document.getElementById('upload-status').innerText = 'Failed to open live camera';
                }
            } else {
                const select = document.getElementById('source-select');
                await fetch('/api/set_source?source=' + encodeURIComponent(select.value));
                updateLiveCameraUI(false);
                highlightFogButton('none');
                document.getElementById('upload-status').innerText = 'Switched to: ' + select.options[select.selectedIndex].text;
            }
        }

        async function setLiveFog(level) {
            const res = await fetch('/api/set_live_fog?level=' + encodeURIComponent(level));
            if (res.ok) {
                const data = await res.json();
                highlightFogButton(data.level);
                const labels = { none: 'Clear (Off)', light: 'Little Fog', medium: 'Medium Fog', dense: 'Dense Fog' };
                document.getElementById('upload-status').innerText = 'Live Camera Fog: ' + (labels[data.level] || data.level);
            }
        }

        async function changeVideoSource() {
            const select = document.getElementById('source-select');
            const val = select.value;
            await fetch('/api/set_source?source=' + encodeURIComponent(val));
            updateLiveCameraUI(false);
            highlightFogButton('none');
            document.getElementById('upload-status').innerText = 'Switched to: ' + select.options[select.selectedIndex].text;
        }

        async function changeEngine() {
            const select = document.getElementById('engine-select');
            const val = select.value;
            const res = await fetch('/api/set_engine?engine=' + encodeURIComponent(val));
            const data = await res.json();
            if (data.success) {
                document.getElementById('upload-status').innerText = 'Active Engine: ' + data.active_engine;
            } else {
                document.getElementById('upload-status').innerText = 'Engine switch failed: ' + (data.error || 'Unknown');
            }
        }

        function uploadCustomVideo(input) {
            if (!input.files || input.files.length === 0) return;
            const file = input.files[0];
            const status = document.getElementById('upload-status');
            status.innerText = "Uploading (" + (file.size / (1024*1024)).toFixed(1) + " MB)...";

            const xhr = new XMLHttpRequest();
            xhr.open("POST", "/api/upload_video?filename=" + encodeURIComponent(file.name), true);

            xhr.upload.onprogress = function(e) {
                if (e.lengthComputable) {
                    const percent = Math.round((e.loaded / e.total) * 100);
                    status.innerText = "Uploading: " + percent + "%";
                }
            };

            xhr.onload = function() {
                try {
                    const json = JSON.parse(xhr.responseText);
                    if (xhr.status === 200 && json.success) {
                        status.innerText = "Success: Playing " + json.filename;
                        const select = document.getElementById('source-select');
                        const opt = document.createElement("option");
                        opt.value = json.source_key;
                        opt.innerText = "Uploaded: " + json.filename;
                        opt.selected = true;
                        select.appendChild(opt);
                    } else {
                        status.innerText = "Upload failed: " + (json.error || xhr.statusText);
                    }
                } catch (e) {
                    status.innerText = "Upload failed (Status " + xhr.status + ")";
                }
            };

            xhr.onerror = function() {
                status.innerText = "Upload network error.";
            };

            xhr.send(file);
        }

        // Pollers: Live stream 400ms, Incidents 3500ms
        updateTelemetry();
        setInterval(updateTelemetry, 400);

        updateIncidents();
        setInterval(updateIncidents, 3500);
    </script>
</body>
</html>
"""


class DashboardHTTPRequestHandler(BaseHTTPRequestHandler):
    """Handles web requests, telemetry, engine selection, MJPEG stream, and uploads concurrently."""

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_DASHBOARD.encode("utf-8"))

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
