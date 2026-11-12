import React from "react";
import { ArrowLeftRight, CheckCircle2, AlertTriangle, Navigation, ShieldCheck, X } from "lucide-react";
import { BENGALURU_HUBS } from "../data/bengaluruData";

export default function DirectionsPanel({
  startHubId,
  endHubId,
  onSelectStart,
  onSelectEnd,
  onSwap,
  routes,
  selectedRouteType,
  onSelectRouteType,
  onStartNavigation,
  onClose,
}) {
  const safeRoute = routes?.safeRoute;
  const standardRoute = routes?.standardRoute;

  return (
    <div className="side-drawer">
      {/* Header */}
      <div className="drawer-header">
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <Navigation size={22} color="var(--g-blue)" />
          <b style={{ fontSize: 16 }}>Route Planner</b>
        </div>
        <button
          className="search-action-btn"
          onClick={onClose}
          style={{ width: 32, height: 32 }}
        >
          <X size={20} />
        </button>
      </div>

      <div className="drawer-body">
        {/* Origin / Destination Inputs */}
        <div
          style={{
            background: "var(--bg-elevated)",
            padding: 12,
            borderRadius: 12,
            marginBottom: 16,
            display: "flex",
            flexDirection: "column",
            gap: 10,
          }}
        >
          {/* Origin */}
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <div
              style={{
                width: 12,
                height: 12,
                borderRadius: "50%",
                background: "#1e8e3e",
                flexShrink: 0,
              }}
            />
            <select
              value={startHubId}
              onChange={(e) => onSelectStart(e.target.value)}
              style={{
                flex: 1,
                padding: "8px 12px",
                borderRadius: 8,
                border: "1px solid var(--border-color)",
                background: "var(--bg-surface)",
                color: "var(--text-primary)",
                fontSize: 14,
                outline: "none",
              }}
            >
              {BENGALURU_HUBS.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name} {h.floodProne ? "⚠️" : ""}
                </option>
              ))}
            </select>
          </div>

          {/* Swap Button */}
          <div style={{ display: "flex", justifyContent: "flex-end", paddingRight: 8 }}>
            <button
              onClick={onSwap}
              style={{
                background: "transparent",
                border: "none",
                cursor: "pointer",
                color: "var(--text-secondary)",
                display: "flex",
                alignItems: "center",
                gap: 4,
                fontSize: 12,
              }}
            >
              <ArrowLeftRight size={14} /> Swap
            </button>
          </div>

          {/* Destination */}
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <div
              style={{
                width: 12,
                height: 12,
                borderRadius: "50%",
                background: "#d93025",
                flexShrink: 0,
              }}
            />
            <select
              value={endHubId}
              onChange={(e) => onSelectEnd(e.target.value)}
              style={{
                flex: 1,
                padding: "8px 12px",
                borderRadius: 8,
                border: "1px solid var(--border-color)",
                background: "var(--bg-surface)",
                color: "var(--text-primary)",
                fontSize: 14,
                outline: "none",
              }}
            >
              {BENGALURU_HUBS.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name} {h.floodProne ? "⚠️" : ""}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Route Comparisons */}
        <div style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 13, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 8 }}>
            AVAILABLE ROUTES
          </div>

          {/* 1. Flood-Safe Route (Recommended) */}
          {safeRoute && (
            <div
              className={`route-card ${selectedRouteType === "safe" ? "selected" : ""}`}
              onClick={() => onSelectRouteType("safe")}
            >
              <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <ShieldCheck size={18} color="#1e8e3e" />
                    <b style={{ color: "#1e8e3e", fontSize: 15 }}>Safe Route (Recommended)</b>
                  </div>
                  <div style={{ fontSize: 22, fontWeight: 700, margin: "4px 0", color: "var(--text-primary)" }}>
                    {safeRoute.durationMins} min
                    <span style={{ fontSize: 14, fontWeight: 500, color: "var(--text-secondary)", marginLeft: 8 }}>
                      ({safeRoute.distanceKm} km)
                    </span>
                  </div>
                  <div style={{ fontSize: 13, color: "#1e8e3e", fontWeight: 600 }}>
                    ✓ Avoids all waterlogged underpasses & drains
                  </div>
                </div>
                <span
                  style={{
                    background: "var(--g-green-subtle)",
                    color: "var(--g-green)",
                    padding: "4px 8px",
                    borderRadius: 8,
                    fontSize: 12,
                    fontWeight: 700,
                  }}
                >
                  Risk: {safeRoute.riskScore}%
                </span>
              </div>
            </div>
          )}

          {/* 2. Direct / High Flood Risk Route */}
          {standardRoute && standardRoute.riskScore > 30 && (
            <div
              className={`route-card ${selectedRouteType === "standard" ? "selected danger" : ""}`}
              onClick={() => onSelectRouteType("standard")}
            >
              <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <AlertTriangle size={18} color="#d93025" />
                    <b style={{ color: "#d93025", fontSize: 14 }}>Direct Route (High Flood Danger)</b>
                  </div>
                  <div style={{ fontSize: 20, fontWeight: 700, margin: "4px 0", color: "var(--text-primary)" }}>
                    {standardRoute.durationMins} min
                    <span style={{ fontSize: 13, fontWeight: 500, color: "var(--text-secondary)", marginLeft: 8 }}>
                      ({standardRoute.distanceKm} km)
                    </span>
                  </div>
                  <div style={{ fontSize: 12, color: "#d93025", fontWeight: 500 }}>
                    ⚠️ Crosses: {standardRoute.floodedSegments.slice(0, 2).join(", ") || "Flood-prone underpass"}
                  </div>
                </div>
                <span
                  style={{
                    background: "var(--g-red-subtle)",
                    color: "var(--g-red)",
                    padding: "4px 8px",
                    borderRadius: 8,
                    fontSize: 12,
                    fontWeight: 700,
                  }}
                >
                  Risk: {standardRoute.riskScore}%
                </span>
              </div>
            </div>
          )}
        </div>

        {/* Steps Preview */}
        {safeRoute && (
          <div style={{ marginBottom: 20 }}>
            <div style={{ fontSize: 13, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 8 }}>
              CORRIDOR SEQUENCE
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {(selectedRouteType === "safe" ? safeRoute : standardRoute)?.steps.map((st, i) => (
                <div
                  key={i}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    fontSize: 13,
                    padding: "6px 10px",
                    borderRadius: 6,
                    background: st.isProne ? "var(--g-red-subtle)" : "var(--bg-elevated)",
                  }}
                >
                  <span style={{ color: st.isProne ? "var(--g-red)" : "inherit" }}>
                    {i + 1}. {st.name}
                  </span>
                  <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                    {st.distKm} km {st.isProne ? "⚠️" : ""}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Start Navigation CTA */}
        <button
          className="btn-primary"
          style={{ width: "100%", height: 48, fontSize: 16 }}
          onClick={onStartNavigation}
        >
          <Navigation size={18} />
          Start Flood-Safe Navigation
        </button>
      </div>
    </div>
  );
}

