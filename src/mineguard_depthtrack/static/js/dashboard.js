/* MineGuard AI Dashboard — Presentation & API Client Layer
 * Strict rules:
 * - Zero fabricated metrics or alerts.
 * - Zero frontend risk calculation (uses backend fields verbatim).
 * - Preserves all existing /api/* and /stream.mjpg contracts.
 */

(function () {
  "use strict";

  const VIEW_META = {
    overview: {
      title: "MineGuard Overview",
      subtitle: "Real-time mine vehicle visibility and safety monitoring",
    },
    live: {
      title: "Live Monitor",
      subtitle: "Active camera stream, object tracking, and visibility enhancement",
    },
    incidents: {
      title: "Incidents",
      subtitle: "Automated safety incident log and snapshot evidence vault",
    },
    fleet: {
      title: "Fleet Coordination",
      subtitle: "Registered mining vehicles, proximity alerts, and shared road hazards",
    },
    telemetry: {
      title: "Telemetry",
      subtitle: "Live perception worker metrics and runtime health status",
    },
  };

  let isLiveCameraActive = false;
  let activePreviewMode = "enhanced";
  let diffPreviewTimer = null;
  let lastTelemetryOkTs = 0;
  let staleCheckTimer = null;

  function el(id) {
    return document.getElementById(id);
  }

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function setText(id, text) {
    const node = el(id);
    if (node) node.textContent = text;
  }

  function riskBadgeClass(risk) {
    const r = String(risk || "").toUpperCase();
    if (r === "CRITICAL" || r === "HIGH" || r === "DANGER" || r === "BLOCKED") return "badge-critical";
    if (r === "CAUTION" || r === "MEDIUM" || r === "WARNING" || r === "DEGRADED") return "badge-warning";
    if (r === "SAFE" || r === "LOW" || r === "ONLINE" || r === "NORMAL" || r === "CLEAR") return "badge-lime";
    return "";
  }

  function riskPriority(risk) {
    const r = String(risk || "").toUpperCase();
    if (r === "CRITICAL" || r === "DANGER") return 4;
    if (r === "HIGH") return 3;
    if (r === "CAUTION" || r === "MEDIUM" || r === "WARNING") return 2;
    if (r === "SAFE" || r === "LOW") return 1;
    return 0;
  }

  function setView(viewName) {
    const key = VIEW_META[viewName] ? viewName : "overview";
    document.querySelectorAll(".nav-pill").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === key);
    });

    setText("page-title", VIEW_META[key].title);
    setText("page-subtitle", VIEW_META[key].subtitle);

    document.querySelectorAll("[data-view-section]").forEach((section) => {
      const views = (section.dataset.viewSection || "").split(/\s+/);
      const visible = key === "overview" || views.includes(key);
      section.classList.toggle("hidden-by-view", !visible);
    });

    const nav = el("main-nav");
    const menuBtn = el("mobile-menu-btn");
    if (nav && nav.classList.contains("open")) {
      nav.classList.remove("open");
      if (menuBtn) menuBtn.setAttribute("aria-expanded", "false");
    }
  }

  function updateConnectionState(state, message) {
    const dot = el("header-dot");
    const banner = el("connection-banner");
    const bannerText = el("connection-banner-text");
    const freshBadge = el("telemetry-freshness-badge");
    const sysCard = el("card-system-status");

    if (dot) {
      dot.className = "status-dot " + (state === "ONLINE" ? "online" : state === "STALE" ? "degraded" : "offline");
    }
    if (freshBadge) {
      freshBadge.className = "badge " + (state === "ONLINE" ? "badge-lime" : state === "STALE" ? "badge-warning" : "badge-critical");
      freshBadge.textContent = state === "ONLINE" ? "LIVE" : state;
    }
    if (sysCard) {
      sysCard.textContent = state;
      sysCard.className = "metric-value " + (state === "ONLINE" ? "lime" : state === "STALE" ? "warning" : "critical");
    }
    if (state === "ONLINE") {
      if (banner) banner.classList.remove("visible", "error");
    } else if (banner && bannerText) {
      bannerText.textContent = message || "Telemetry connection issue.";
      banner.classList.add("visible");
      banner.classList.toggle("error", state === "OFFLINE");
    }
  }

  async function updateTelemetry() {
    try {
      const res = await fetch("/api/telemetry?t=" + Date.now(), { cache: "no-store" });
      if (!res.ok) {
        updateConnectionState("OFFLINE", "Backend returned HTTP " + res.status + " for /api/telemetry.");
        return;
      }
      const data = await res.json();
      lastTelemetryOkTs = Date.now();
      const nowLabel = new Date(lastTelemetryOkTs).toLocaleTimeString();

      const sysStatus = data.system_status === "OFFLINE" ? "OFFLINE" : "ONLINE";
      updateConnectionState(
        sysStatus,
        sysStatus === "OFFLINE" ? "Perception backend reported OFFLINE." : ""
      );

      // Header status
      const engineName = data.active_engine || "N/A";
      setText(
        "pipeline-status",
        sysStatus === "ONLINE" ? "Engine Active (" + engineName + ")" : "Engine Offline"
      );

      // Engine badges
      const engineBadge = el("engine-status-badge");
      if (engineBadge) {
        if (data.active_engine === "UnifiedMineGuardPerception") {
          engineBadge.className = "badge badge-lime";
          engineBadge.textContent = "Unified";
        } else if (data.active_engine === "MineGuardIntegratedSystem") {
          engineBadge.className = "badge badge-warning";
          engineBadge.textContent = "Fallback";
        } else {
          engineBadge.className = "badge";
          engineBadge.textContent = data.active_engine || "N/A";
        }
      }

      // Road Clearance Strip
      const roadBar = el("road-clearance-bar");
      const roadTag = el("road-status-tag");
      const statusClass = data.road_status_class || "clear";
      if (roadBar) {
        roadBar.className = "clearance-strip " + statusClass;
      }
      if (roadTag) {
        const badgeType =
          statusClass === "blocked" ? "badge-critical" : statusClass === "caution" ? "badge-warning" : "badge-lime";
        roadTag.className = "badge " + badgeType;
        roadTag.textContent = data.road_status || "N/A";
      }
      setText("road-banner-text", data.road_status_detail || "No status detail reported.");

      const fpsText = data.fps !== undefined && data.fps !== null ? data.fps.toFixed(1) : "N/A";
      const latencyText = data.latency_ms !== undefined && data.latency_ms !== null ? data.latency_ms.toFixed(1) + " ms" : "N/A";
      const frameText = data.worker_frame_id !== undefined && data.worker_frame_id !== null ? "#" + data.worker_frame_id : "N/A";
      const fogText = data.fog_condition !== undefined && data.fog_condition !== null ? data.fog_condition : "N/A";
      const modeText = data.pipeline_mode !== undefined && data.pipeline_mode !== null ? data.pipeline_mode : "N/A";
      const countText =
        data.active_vehicles_count !== undefined && data.active_vehicles_count !== null
          ? String(data.active_vehicles_count)
          : "N/A";

      setText("banner-fps", "FPS: " + fpsText);
      setText("card-last-update", "Last update: " + nowLabel);
      setText("metric-obstacles-count", countText);
      setText("card-frame-meta", "Frame: " + frameText);
      setText("metric-fog", fogText);
      setText("card-mode-badge", modeText);
      setText("enh-mode-badge", modeText);

      const roadMetric = el("metric-road-status");
      if (roadMetric) {
        roadMetric.textContent = data.road_status || "N/A";
        roadMetric.className =
          "metric-value " + (statusClass === "blocked" ? "critical" : statusClass === "caution" ? "warning" : "lime");
      }

      // Telemetry panel
      setText("telem-fps", fpsText === "N/A" ? "N/A" : fpsText + " FPS");
      setText("metric-latency", latencyText);
      setText("metric-mode", modeText);
      setText("metric-frame-id", frameText);
      setText("telem-engine", engineName);
      setText("telem-fog", fogText);
      setText("telem-road", data.road_status || "N/A");
      setText("telem-updated", nowLabel);

      // Vehicles & Safety Focus Panel (strictly using backend risk_tier)
      const vehicles = Array.isArray(data.vehicles) ? data.vehicles : [];
      let topVehicle = null;
      for (const v of vehicles) {
        if (!topVehicle) {
          topVehicle = v;
        } else if (riskPriority(v.risk_tier) > riskPriority(topVehicle.risk_tier)) {
          topVehicle = v;
        } else if (
          riskPriority(v.risk_tier) === riskPriority(topVehicle.risk_tier) &&
          typeof v.distance_m === "number" &&
          (typeof topVehicle.distance_m !== "number" || v.distance_m < topVehicle.distance_m)
        ) {
          topVehicle = v;
        }
      }

      const cardRiskBadge = el("card-risk-badge");
      const safetyBadge = el("safety-panel-badge");
      const topRisk = topVehicle && topVehicle.risk_tier ? topVehicle.risk_tier : vehicles.length === 0 ? "CLEAR" : "UNKNOWN";
      const badgeCls = riskBadgeClass(topRisk);

      if (cardRiskBadge) {
        cardRiskBadge.className = "badge " + badgeCls;
        cardRiskBadge.textContent = topRisk;
      }
      if (safetyBadge) {
        safetyBadge.className = "badge " + badgeCls;
        safetyBadge.textContent = topRisk;
      }
      setText(
        "card-alert-meta",
        vehicles.length === 0 ? "No active obstacles" : vehicles.length + " tracked object(s)"
      );

      if (topVehicle) {
        setText(
          "safety-object-label",
          (topVehicle.class_name || "VEHICLE") + " #" + (topVehicle.track_id !== undefined ? topVehicle.track_id : "N/A")
        );
        setText("safety-distance", topVehicle.distance_m !== null && topVehicle.distance_m !== undefined ? topVehicle.distance_m + " m" : "N/A");
        setText("safety-ttc", topVehicle.ttc_s !== null && topVehicle.ttc_s !== undefined ? topVehicle.ttc_s + " s" : "N/A");
        setText("safety-speed", topVehicle.speed_kmh !== null && topVehicle.speed_kmh !== undefined ? topVehicle.speed_kmh + " km/h" : "N/A");
        setText("safety-track-id", topVehicle.track_id !== undefined && topVehicle.track_id !== null ? "#" + topVehicle.track_id : "N/A");
        setText(
          "safety-reason",
          topVehicle.risk_reason || topVehicle.alert_reason || data.road_status_detail || "Reported by backend perception engine."
        );
      } else {
        setText("safety-object-label", "No Active Target");
        setText("safety-distance", "N/A");
        setText("safety-ttc", "N/A");
        setText("safety-speed", "N/A");
        setText("safety-track-id", "N/A");
        setText("safety-reason", data.road_status_detail || "No tracked vehicles in frame.");
      }

      // Tracked obstacles table
      const tbody = el("vehicle-tbody");
      if (tbody) {
        if (vehicles.length === 0) {
          tbody.innerHTML = '<tr><td colspan="5" class="empty-cell">Road is clear — No obstacles detected.</td></tr>';
        } else {
          tbody.innerHTML = vehicles
            .map((v) => {
              const ttc = v.ttc_s !== null && v.ttc_s !== undefined ? escapeHtml(v.ttc_s) + " s" : "N/A";
              const dist = v.distance_m !== null && v.distance_m !== undefined ? escapeHtml(v.distance_m) + " m" : "N/A";
              const speed = v.speed_kmh !== null && v.speed_kmh !== undefined ? escapeHtml(v.speed_kmh) + " km/h" : "N/A";
              const riskTier = v.risk_tier || "UNKNOWN";
              const cls = escapeHtml(v.class_name || "VEHICLE");
              const id = escapeHtml(v.track_id !== undefined && v.track_id !== null ? v.track_id : "N/A");
              return (
                "<tr>" +
                `<td class="td-primary">${cls} #${id}</td>` +
                `<td class="td-mono">${dist}</td>` +
                `<td class="td-mono">${speed}</td>` +
                `<td class="td-mono">${ttc}</td>` +
                `<td><span class="badge ${riskBadgeClass(riskTier)}">${escapeHtml(riskTier)}</span></td>` +
                "</tr>"
              );
            })
            .join("");
        }
      }
    } catch (err) {
      console.error("Telemetry error:", err);
      updateConnectionState("OFFLINE", "Unable to reach /api/telemetry. Retrying...");
    }
  }

  async function updateIncidents() {
    try {
      const [sumRes, listRes] = await Promise.all([
        fetch("/api/incidents/summary?t=" + Date.now(), { cache: "no-store" }),
        fetch("/api/incidents/list?t=" + Date.now(), { cache: "no-store" }),
      ]);

      if (sumRes.ok) {
        const s = await sumRes.json();
        setText("inc-total-count", s.total_incidents !== undefined ? String(s.total_incidents) : "N/A");
        setText("inc-critical-count", s.critical_incidents !== undefined ? String(s.critical_incidents) : "N/A");
        setText("inc-near-miss-count", s.near_misses !== undefined ? String(s.near_misses) : "N/A");
        setText("inc-hazard-count", s.road_hazard_incidents !== undefined ? String(s.road_hazard_incidents) : "N/A");
        setText("inc-today-count", s.today_incidents !== undefined ? String(s.today_incidents) : "N/A");
      }

      if (listRes.ok) {
        const list = await listRes.json();
        const tbody = el("incidents-tbody");
        if (!tbody) return;
        if (!Array.isArray(list) || list.length === 0) {
          tbody.innerHTML = '<tr><td colspan="6" class="empty-cell">No incident events recorded.</td></tr>';
        } else {
          tbody.innerHTML = list
            .map((inc) => {
              const sev = inc.severity || "UNKNOWN";
              const timeStr = inc.timestamp ? new Date(inc.timestamp * 1000).toLocaleTimeString() : "N/A";
              const ttc = typeof inc.ttc_seconds === "number" ? inc.ttc_seconds.toFixed(1) + "s" : "N/A";
              const dist = typeof inc.distance_m === "number" ? inc.distance_m.toFixed(1) + "m" : "N/A";
              const safeId = escapeHtml(inc.incident_id || "");
              const safeType = escapeHtml(inc.event_type || "EVENT");
              const safeVeh = escapeHtml(inc.vehicle_id || "N/A");
              const safeDesc = escapeHtml(inc.description || "");
              const encodedPath = encodeURIComponent(inc.video_path || "");
              return (
                "<tr>" +
                `<td class="td-mono">${escapeHtml(timeStr)}</td>` +
                `<td><span class="badge ${riskBadgeClass(sev)}">${escapeHtml(sev)}</span></td>` +
                `<td class="td-primary">${safeVeh}</td>` +
                `<td title="${safeDesc}">${safeType}</td>` +
                `<td class="td-mono">${escapeHtml(ttc)} / ${escapeHtml(dist)}</td>` +
                `<td><button type="button" class="btn btn-sm" data-inc-id="${safeId}" data-inc-path="${encodedPath}" data-inc-type="${safeType}" data-inc-desc="${safeDesc}">View</button></td>` +
                "</tr>"
              );
            })
            .join("");

          tbody.querySelectorAll("button[data-inc-id]").forEach((btn) => {
            btn.addEventListener("click", () => {
              previewIncidentSnapshot(
                btn.dataset.incId,
                btn.dataset.incPath,
                btn.dataset.incType,
                btn.dataset.incDesc
              );
            });
          });
        }
      }
    } catch (err) {
      console.error("Incident fetch error:", err);
    }
  }

  async function updateFleet() {
    try {
      const [sumRes, vehRes, alertRes, hazRes] = await Promise.all([
        fetch("/api/fleet/summary?t=" + Date.now(), { cache: "no-store" }),
        fetch("/api/fleet/vehicles?t=" + Date.now(), { cache: "no-store" }),
        fetch("/api/fleet/alerts?t=" + Date.now(), { cache: "no-store" }),
        fetch("/api/fleet/hazards?t=" + Date.now(), { cache: "no-store" }),
      ]);

      const badge = el("fleet-status-badge");
      if (sumRes.ok) {
        const s = await sumRes.json();
        setText("fleet-total-vehicles", s.total_vehicles !== undefined ? String(s.total_vehicles) : "N/A");
        setText(
          "fleet-online-vehicles",
          s.online_vehicles !== undefined ? String(s.online_vehicles) : s.active_vehicles !== undefined ? String(s.active_vehicles) : "N/A"
        );
        setText("fleet-active-alerts", s.active_alerts !== undefined ? String(s.active_alerts) : "N/A");
        setText("fleet-shared-hazards", s.shared_hazards !== undefined ? String(s.shared_hazards) : "N/A");
        if (badge) {
          badge.className = "badge badge-lime";
          badge.textContent = "API ACTIVE";
        }
      } else if (badge) {
        badge.className = "badge badge-warning";
        badge.textContent = "UNAVAILABLE";
      }

      if (vehRes.ok) {
        const vehicles = await vehRes.json();
        const tbody = el("fleet-vehicles-tbody");
        if (tbody) {
          if (!Array.isArray(vehicles) || vehicles.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="empty-cell">No fleet vehicles registered.</td></tr>';
          } else {
            tbody.innerHTML = vehicles
              .map((v) => {
                const name = escapeHtml(v.vehicle_name || v.vehicle_id || "N/A");
                const vType = escapeHtml(v.vehicle_type || "N/A");
                const status = escapeHtml(v.connection_status || v.status || "UNKNOWN");
                const speed =
                  v.speed_kmh !== undefined && v.speed_kmh !== null ? escapeHtml(Number(v.speed_kmh).toFixed(1)) + " km/h" : "N/A";
                const src = v.is_simulated ? "Simulated" : "Live";
                return (
                  "<tr>" +
                  `<td class="td-primary">${name}</td>` +
                  `<td>${vType}</td>` +
                  `<td><span class="badge ${riskBadgeClass(status)}">${status}</span></td>` +
                  `<td class="td-mono">${speed}</td>` +
                  `<td>${src}</td>` +
                  "</tr>"
                );
              })
              .join("");
          }
        }
      }

      const combined = [];
      if (alertRes.ok) {
        const alerts = await alertRes.json();
        if (Array.isArray(alerts)) {
          alerts.forEach((a) => {
            combined.push({
              title: a.alert_type || a.type || "PROXIMITY ALERT",
              severity: a.severity || "WARNING",
              details: a.message || a.description || (a.distance_m !== undefined ? a.distance_m + " m" : "N/A"),
            });
          });
        }
      }
      if (hazRes.ok) {
        const hazards = await hazRes.json();
        if (Array.isArray(hazards)) {
          hazards.forEach((h) => {
            combined.push({
              title: h.hazard_type || "SHARED HAZARD",
              severity: h.severity || "CAUTION",
              details: h.description || h.message || "Reported by fleet",
            });
          });
        }
      }

      const alertBody = el("fleet-alerts-tbody");
      if (alertBody) {
        if (combined.length === 0) {
          alertBody.innerHTML = '<tr><td colspan="3" class="empty-cell">No active fleet alerts or shared hazards.</td></tr>';
        } else {
          alertBody.innerHTML = combined
            .map(
              (item) =>
                "<tr>" +
                `<td class="td-primary">${escapeHtml(item.title)}</td>` +
                `<td><span class="badge ${riskBadgeClass(item.severity)}">${escapeHtml(item.severity)}</span></td>` +
                `<td>${escapeHtml(item.details)}</td>` +
                "</tr>"
            )
            .join("");
        }
      }
    } catch (err) {
      console.error("Fleet fetch error:", err);
      const badge = el("fleet-status-badge");
      if (badge) {
        badge.className = "badge badge-critical";
        badge.textContent = "ERROR";
      }
    }
  }

  function previewIncidentSnapshot(incId, encodedPath, eventType, description) {
    const path = decodeURIComponent(encodedPath || "");
    const modal = el("snapshot-modal");
    const img = el("snapshot-modal-img");
    setText("snapshot-modal-title", "Incident Evidence Snapshot — " + incId);
    if (img) {
      img.src = "/api/incidents/snapshot?id=" + encodeURIComponent(incId) + "&path=" + encodeURIComponent(path);
    }
    const meta = el("snapshot-modal-meta");
    if (meta) {
      meta.innerHTML =
        `<strong>Event:</strong> ${escapeHtml(eventType)} | <strong>ID:</strong> ${escapeHtml(incId)}<br>` +
        `<strong>Details:</strong> ${escapeHtml(description || "Automated safety trigger snapshot captured.")}`;
    }
    if (modal) modal.classList.add("open");
  }

  function closeSnapshotModal() {
    const img = el("snapshot-modal-img");
    if (img) img.src = "";
    const modal = el("snapshot-modal");
    if (modal) modal.classList.remove("open");
  }

  async function refreshInlinePreview() {
    const ts = Date.now();
    const img = el("inline-preview-img");
    const empty = el("inline-preview-empty");
    if (img) {
      img.onload = () => {
        if (empty) empty.classList.remove("visible");
      };
      img.onerror = () => {
        if (empty) empty.classList.add("visible");
      };
      img.src = "/api/preview/" + activePreviewMode + "?t=" + ts;
    }

    try {
      const res = await fetch("/api/preview/stats?t=" + ts, { cache: "no-store" });
      if (res.ok) {
        const m = await res.json();
        if (m.available) {
          const cSign = m.contrast_gain_pct >= 0 ? "+" : "";
          const sSign = m.sharpness_gain_pct >= 0 ? "+" : "";
          setText("enh-contrast-val", `${m.contrast_before} → ${m.contrast_after} (${cSign}${m.contrast_gain_pct}%)`);
          setText("enh-sharpness-val", `${m.sharpness_before} → ${m.sharpness_after} (${sSign}${m.sharpness_gain_pct}%)`);
          setText("enh-delta-val", `${m.mean_pixel_delta} / 255`);
        }
      }
    } catch (err) {
      console.error("Inline preview stats error:", err);
    }
  }

  async function refreshDifferencePreview() {
    const ts = Date.now();
    const rawImg = el("diff-raw-img");
    const enhImg = el("diff-enhanced-img");
    const diffImg = el("diff-heatmap-img");
    if (rawImg) rawImg.src = "/api/preview/raw?t=" + ts;
    if (enhImg) enhImg.src = "/api/preview/enhanced?t=" + ts;
    if (diffImg) diffImg.src = "/api/preview/diff?t=" + ts;

    const mode = el("metric-mode") ? el("metric-mode").textContent : "N/A";
    const fog = el("metric-fog") ? el("metric-fog").textContent : "N/A";
    setText("diff-mode-badge", mode + " + DCP");

    try {
      const res = await fetch("/api/preview/stats?t=" + ts, { cache: "no-store" });
      if (res.ok) {
        const m = await res.json();
        if (m.available) {
          const cSign = m.contrast_gain_pct >= 0 ? "+" : "";
          const sSign = m.sharpness_gain_pct >= 0 ? "+" : "";
          setText("diff-contrast-stat", `${m.contrast_before} → ${m.contrast_after} (${cSign}${m.contrast_gain_pct}%)`);
          setText("diff-sharpness-stat", `${m.sharpness_before} → ${m.sharpness_after} (${sSign}${m.sharpness_gain_pct}%)`);
          setText("diff-delta-stat", `${m.mean_pixel_delta} / 255`);
        }
      }
    } catch (err) {
      console.error("Preview stats error:", err);
    }

    setText(
      "diff-preview-meta",
      `Active Mode: ${mode} | Condition: ${fog} | Enhancement: Dark Channel Prior (DCP) dehazing + LAB CLAHE + contrast stretch + unsharp mask.`
    );
  }

  function openDifferencePreview() {
    const modal = el("diff-preview-modal");
    if (modal) modal.classList.add("open");
    refreshDifferencePreview();
    if (diffPreviewTimer) clearInterval(diffPreviewTimer);
    diffPreviewTimer = setInterval(refreshDifferencePreview, 600);
  }

  function closeDifferencePreview() {
    if (diffPreviewTimer) {
      clearInterval(diffPreviewTimer);
      diffPreviewTimer = null;
    }
    ["diff-raw-img", "diff-enhanced-img", "diff-heatmap-img"].forEach((id) => {
      const node = el(id);
      if (node) node.src = "";
    });
    const modal = el("diff-preview-modal");
    if (modal) modal.classList.remove("open");
  }

  async function resetIncidentHistory() {
    if (!confirm("Clear all Automatic Incident Recorder history, logs, and saved snapshots/videos?")) return;
    try {
      const res = await fetch("/api/incidents/reset", { method: "POST" });
      if (res.ok) {
        closeSnapshotModal();
        await updateIncidents();
      } else {
        alert("Failed to reset incident history.");
      }
    } catch (err) {
      console.error("Reset incident history error:", err);
      alert("Error resetting incident history.");
    }
  }

  function updateLiveCameraUI(active) {
    isLiveCameraActive = active;
    const btn = el("live-camera-btn");
    const label = el("live-cam-label");
    const fogControls = el("live-fog-controls");
    if (btn) btn.classList.toggle("btn-danger", active);
    if (label) label.textContent = active ? "Stop Camera" : "Live Camera";
    if (fogControls) fogControls.classList.toggle("visible", active);
  }

  function highlightFogButton(level) {
    document.querySelectorAll(".fog-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.fog === level);
    });
  }

  async function toggleLiveCamera() {
    if (!isLiveCameraActive) {
      try {
        const res = await fetch("/api/set_source?source=live_camera");
        const data = await res.json();
        if (data.success) {
          updateLiveCameraUI(true);
          highlightFogButton("none");
          setText("active-source-label", "Live Camera (camera:0)");
          setText("upload-status", "Live Camera Active");
        } else {
          setText("upload-status", "Failed to open live camera");
        }
      } catch (err) {
        setText("upload-status", "Camera switch error");
      }
    } else {
      const select = el("source-select");
      if (!select) return;
      await fetch("/api/set_source?source=" + encodeURIComponent(select.value));
      updateLiveCameraUI(false);
      highlightFogButton("none");
      const text = select.options[select.selectedIndex].text;
      setText("active-source-label", text);
      setText("upload-status", "Source: " + text);
    }
  }

  async function setLiveFog(level) {
    try {
      const res = await fetch("/api/set_live_fog?level=" + encodeURIComponent(level));
      if (res.ok) {
        const data = await res.json();
        highlightFogButton(data.level);
        const labels = { none: "Clear (Off)", light: "Little Fog", medium: "Medium Fog", dense: "Dense Fog" };
        setText("upload-status", "Fog Simulation: " + (labels[data.level] || data.level));
      }
    } catch (err) {
      setText("upload-status", "Fog switch failed");
    }
  }

  async function changeVideoSource() {
    const select = el("source-select");
    if (!select) return;
    const val = select.value;
    try {
      await fetch("/api/set_source?source=" + encodeURIComponent(val));
      updateLiveCameraUI(false);
      highlightFogButton("none");
      const text = select.options[select.selectedIndex].text;
      setText("active-source-label", text);
      setText("upload-status", "Switched source");
    } catch (err) {
      setText("upload-status", "Source switch failed");
    }
  }

  async function changeEngine() {
    const select = el("engine-select");
    if (!select) return;
    const val = select.value;
    try {
      const res = await fetch("/api/set_engine?engine=" + encodeURIComponent(val));
      const data = await res.json();
      if (data.success) {
        setText("upload-status", "Engine: " + data.active_engine);
      } else {
        setText("upload-status", "Engine error: " + (data.error || "Unknown"));
      }
    } catch (err) {
      setText("upload-status", "Engine switch failed");
    }
  }

  function uploadCustomVideo(input) {
    if (!input.files || input.files.length === 0) return;
    const file = input.files[0];
    setText("upload-status", "Uploading (" + (file.size / (1024 * 1024)).toFixed(1) + " MB)...");

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload_video?filename=" + encodeURIComponent(file.name), true);

    xhr.upload.onprogress = function (e) {
      if (e.lengthComputable) {
        setText("upload-status", "Uploading: " + Math.round((e.loaded / e.total) * 100) + "%");
      }
    };

    xhr.onload = function () {
      try {
        const json = JSON.parse(xhr.responseText);
        if (xhr.status === 200 && json.success) {
          setText("upload-status", "Playing: " + json.filename);
          const select = el("source-select");
          if (select) {
            const opt = document.createElement("option");
            opt.value = json.source_key;
            opt.textContent = "Uploaded: " + json.filename;
            opt.selected = true;
            select.appendChild(opt);
            setText("active-source-label", opt.textContent);
          }
        } else {
          setText("upload-status", "Upload failed: " + (json.error || xhr.statusText));
        }
      } catch (e) {
        setText("upload-status", "Upload failed (HTTP " + xhr.status + ")");
      }
    };

    xhr.onerror = function () {
      setText("upload-status", "Upload network error");
    };

    xhr.send(file);
  }

  function reconnectStream() {
    const img = el("stream-img");
    const overlay = el("stream-overlay");
    const badge = el("stream-status-badge");
    if (badge) {
      badge.className = "badge badge-warning";
      badge.textContent = "CONNECTING";
    }
    if (overlay) {
      setText("stream-overlay-title", "Reconnecting to video stream...");
      setText("stream-overlay-sub", "Requesting /stream.mjpg");
      overlay.classList.add("visible");
    }
    if (img) {
      img.src = "/stream.mjpg?t=" + Date.now();
    }
  }

  function bindStreamEvents() {
    const img = el("stream-img");
    const overlay = el("stream-overlay");
    const badge = el("stream-status-badge");
    if (!img) return;

    img.addEventListener("load", () => {
      if (overlay) overlay.classList.remove("visible");
      if (badge) {
        badge.className = "badge badge-lime";
        badge.textContent = "LIVE";
      }
    });

    img.addEventListener("error", () => {
      if (overlay) {
        setText("stream-overlay-title", "Stream disconnected");
        setText("stream-overlay-sub", "Unable to load /stream.mjpg. Check backend or reconnect.");
        overlay.classList.add("visible");
      }
      if (badge) {
        badge.className = "badge badge-critical";
        badge.textContent = "DISCONNECTED";
      }
    });
  }

  function bindEvents() {
    document.querySelectorAll(".nav-pill").forEach((btn) => {
      btn.addEventListener("click", () => setView(btn.dataset.view));
    });

    const brand = el("brand-link");
    if (brand) {
      brand.addEventListener("click", (e) => {
        e.preventDefault();
        setView("overview");
      });
    }

    const menuBtn = el("mobile-menu-btn");
    const nav = el("main-nav");
    if (menuBtn && nav) {
      menuBtn.addEventListener("click", () => {
        const open = nav.classList.toggle("open");
        menuBtn.setAttribute("aria-expanded", String(open));
      });
    }

    const sourceSelect = el("source-select");
    if (sourceSelect) sourceSelect.addEventListener("change", changeVideoSource);

    const engineSelect = el("engine-select");
    if (engineSelect) engineSelect.addEventListener("change", changeEngine);

    const uploadBtn = el("upload-trigger-btn");
    const uploadInput = el("video-upload");
    if (uploadBtn && uploadInput) {
      uploadBtn.addEventListener("click", () => uploadInput.click());
      uploadInput.addEventListener("change", () => uploadCustomVideo(uploadInput));
    }

    const liveCamBtn = el("live-camera-btn");
    if (liveCamBtn) liveCamBtn.addEventListener("click", toggleLiveCamera);

    document.querySelectorAll(".fog-btn").forEach((btn) => {
      btn.addEventListener("click", () => setLiveFog(btn.dataset.fog));
    });

    const reconnectBtn = el("reconnect-stream-btn");
    if (reconnectBtn) reconnectBtn.addEventListener("click", reconnectStream);

    const overlayReconnect = el("overlay-reconnect-btn");
    if (overlayReconnect) overlayReconnect.addEventListener("click", reconnectStream);

    const retryTelem = el("retry-telemetry-btn");
    if (retryTelem) retryTelem.addEventListener("click", updateTelemetry);

    const fsBtn = el("fullscreen-btn");
    const stage = el("video-stage");
    if (fsBtn && stage) {
      fsBtn.addEventListener("click", () => {
        if (!document.fullscreenElement) {
          stage.requestFullscreen?.().catch(() => {});
        } else {
          document.exitFullscreen?.().catch(() => {});
        }
      });
    }

    const openDiffBtn = el("open-diff-btn");
    if (openDiffBtn) openDiffBtn.addEventListener("click", openDifferencePreview);

    const closeDiffBtn = el("close-diff-btn");
    if (closeDiffBtn) closeDiffBtn.addEventListener("click", closeDifferencePreview);

    const closeSnapBtn = el("close-snapshot-btn");
    if (closeSnapBtn) closeSnapBtn.addEventListener("click", closeSnapshotModal);

    const resetBtn = el("reset-incidents-btn");
    if (resetBtn) resetBtn.addEventListener("click", resetIncidentHistory);

    document.querySelectorAll("[data-preview-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activePreviewMode = btn.dataset.previewMode;
        document.querySelectorAll("[data-preview-mode]").forEach((b) => {
          b.classList.toggle("active", b === btn);
        });
        refreshInlinePreview();
      });
    });

    const enhRefresh = el("enh-refresh-btn");
    if (enhRefresh) enhRefresh.addEventListener("click", refreshInlinePreview);

    const enhLoad = el("inline-load-preview-btn");
    if (enhLoad) enhLoad.addEventListener("click", refreshInlinePreview);

    // Close modals with Escape or backdrop click
    ["diff-preview-modal", "snapshot-modal"].forEach((id) => {
      const overlay = el(id);
      if (overlay) {
        overlay.addEventListener("click", (e) => {
          if (e.target === overlay) {
            if (id === "diff-preview-modal") closeDifferencePreview();
            else closeSnapshotModal();
          }
        });
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeDifferencePreview();
        closeSnapshotModal();
      }
    });
  }

  function startStaleMonitor() {
    if (staleCheckTimer) clearInterval(staleCheckTimer);
    staleCheckTimer = setInterval(() => {
      if (lastTelemetryOkTs > 0 && Date.now() - lastTelemetryOkTs > 3000) {
        updateConnectionState("STALE", "Telemetry has not updated for more than 3 seconds.");
      }
    }, 1500);
  }

  function init() {
    bindEvents();
    bindStreamEvents();
    setView("overview");

    updateTelemetry();
    setInterval(updateTelemetry, 400);

    updateIncidents();
    setInterval(updateIncidents, 3500);

    updateFleet();
    setInterval(updateFleet, 3000);

    refreshInlinePreview();
    setInterval(refreshInlinePreview, 2000);

    startStaleMonitor();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
