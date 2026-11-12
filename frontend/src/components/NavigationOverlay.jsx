import React, { useState } from "react";
import {
  CornerUpLeft,
  CornerUpRight,
  ArrowUp,
  RotateCcw,
  AlertOctagon,
  X,
  Play,
  Pause,
  FastForward,
  RefreshCw,
  Radio,
  Eye,
  SkipForward,
  SkipBack,
} from "lucide-react";

export default function NavigationOverlay({
  activeRoute,
  navLocation,
  navMode, // 'live_gps' | 'preview'
  onToggleNavMode,
  onExitNavigation,
  onTriggerReroute,
  isRerouted,
  isPaused,
  onTogglePause,
  simSpeed,
  onChangeSimSpeed,
  onNextStep,
  onPrevStep,
}) {
  const [alertDismissed, setAlertDismissed] = useState(false);

  if (!activeRoute) return null;

  const currentStep = navLocation?.currentStep || activeRoute.steps?.[0] || {
    instruction: "Continue straight on road",
    name: "Main Arterial Road",
    distM: 350,
    modifier: "straight",
  };

  const distToNext = navLocation?.distToNextStep ?? currentStep.distM ?? 300;
  const modifier = currentStep.modifier || "straight";

  const renderManeuverIcon = () => {
    if (modifier.includes("left")) {
      return <CornerUpLeft size={28} color="#ffffff" strokeWidth={2.5} />;
    }
    if (modifier.includes("right")) {
      return <CornerUpRight size={28} color="#ffffff" strokeWidth={2.5} />;
    }
    if (modifier.includes("uturn")) {
      return <RotateCcw size={28} color="#ffffff" strokeWidth={2.5} />;
    }
    return <ArrowUp size={28} color="#ffffff" strokeWidth={2.5} />;
  };

  const distDisplay =
    distToNext <= 40
      ? "Turn now"
      : distToNext < 1000
      ? `In ${distToNext} m`
      : `In ${(distToNext / 1000).toFixed(1)} km`;

  return (
    <>
      {/* Top Turn-by-Turn Banner (Google Maps Navigation Style) */}
      <div className="nav-header-banner">
        <div className="nav-maneuver">
          <div className="maneuver-icon-box">{renderManeuverIcon()}</div>
          <div className="nav-instruction">
            <span className="nav-dist">{distDisplay}</span>
            <span className="nav-street">
              {currentStep.instruction || `Continue onto ${currentStep.name}`}
            </span>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {/* Mode Badge Toggle */}
          <button
            onClick={onToggleNavMode}
            style={{
              background: navMode === "live_gps" ? "rgba(255,255,255,0.25)" : "#1a73e8",
              border: "1px solid rgba(255,255,255,0.4)",
              color: "#ffffff",
              padding: "4px 10px",
              borderRadius: 14,
              cursor: "pointer",
              fontSize: 11,
              fontWeight: 600,
              display: "flex",
              alignItems: "center",
              gap: 5,
            }}
            title="Toggle between Live Device GPS and Trip Preview simulation"
          >
            {navMode === "live_gps" ? (
              <>
                <Radio size={12} /> Live GPS
              </>
            ) : (
              <>
                <Eye size={12} /> Preview
              </>
            )}
          </button>

          <button
            onClick={onExitNavigation}
            style={{
              background: "rgba(0,0,0,0.25)",
              border: "none",
              color: "#ffffff",
              padding: 8,
              borderRadius: "50%",
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
            title="Exit Navigation"
          >
            <X size={20} />
          </button>
        </div>
      </div>

      {/* Dynamic Hazard Alert Popup */}
      {isRerouted && !alertDismissed && (
        <div className="hazard-alert-banner">
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <AlertOctagon size={24} color="#ffffff" />
            <div>
              <b style={{ fontSize: 14 }}>Flash Flood Ahead! Recalculating Detour...</b>
              <div style={{ fontSize: 12, opacity: 0.95 }}>
                Silk Board Underpass waterlogged (2.5 ft). Switched to Safe Elevated Bypass.
              </div>
            </div>
          </div>
          <button
            onClick={() => setAlertDismissed(true)}
            style={{
              background: "transparent",
              border: "none",
              color: "#ffffff",
              cursor: "pointer",
              fontSize: 18,
            }}
          >
            ✕
          </button>
        </div>
      )}

      {/* Bottom Live Navigation Stats & Controls Bar */}
      <div className="nav-bottom-bar">
        <div className="nav-stats">
          <span className="nav-eta">
            {navLocation?.remainingMins ?? activeRoute.durationMins} min
          </span>
          <div style={{ display: "flex", flexDirection: "column" }}>
            <span className="nav-meta">
              {navLocation?.remainingKm ?? activeRoute.distanceKm} km •{" "}
              {navMode === "live_gps"
                ? `${navLocation?.speed || 0} km/h (Static/Real-time)`
                : `${navLocation?.speed || 40} km/h (Simulated)`}
            </span>
            <span
              style={{
                fontSize: 11,
                color: isRerouted ? "var(--g-green)" : "var(--g-green)",
                fontWeight: 600,
              }}
            >
              {navMode === "live_gps"
                ? "📍 Connected to Device GPS sensor"
                : "🎬 Trip Preview Active"}
            </span>
          </div>
        </div>

        {/* Navigation Controls */}
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {navMode === "preview" ? (
            <>
              {/* Step Back */}
              <button
                onClick={onPrevStep}
                className="search-action-btn"
                style={{
                  width: 34,
                  height: 34,
                  background: "var(--bg-elevated)",
                  border: "1px solid var(--border-color)",
                }}
                title="Previous Turn"
              >
                <SkipBack size={15} />
              </button>

              {/* Play/Pause */}
              <button
                onClick={onTogglePause}
                className="search-action-btn"
                style={{
                  width: 36,
                  height: 36,
                  background: "var(--bg-elevated)",
                  border: "1px solid var(--border-color)",
                }}
                title={isPaused ? "Resume Preview Drive" : "Pause Preview Drive"}
              >
                {isPaused ? <Play size={16} color="var(--g-green)" /> : <Pause size={16} />}
              </button>

              {/* Step Forward */}
              <button
                onClick={onNextStep}
                className="search-action-btn"
                style={{
                  width: 34,
                  height: 34,
                  background: "var(--bg-elevated)",
                  border: "1px solid var(--border-color)",
                }}
                title="Next Turn"
              >
                <SkipForward size={15} />
              </button>

              {/* Speed Multiplier */}
              <button
                onClick={onChangeSimSpeed}
                className="chip"
                style={{ height: 34, padding: "0 8px", fontSize: 12, fontWeight: 700 }}
                title="Simulation speed multiplier"
              >
                <FastForward size={13} />
                {simSpeed}x
              </button>
            </>
          ) : (
            /* In live GPS mode, inform the user */
            <div
              style={{
                fontSize: 12,
                color: "var(--text-secondary)",
                padding: "4px 8px",
                background: "var(--bg-elevated)",
                borderRadius: 8,
              }}
            >
              Waiting for physical movement...
            </div>
          )}

          {/* Test Flood Reroute Button */}
          {!isRerouted && (
            <button
              onClick={onTriggerReroute}
              className="btn-danger"
              style={{ height: 34, fontSize: 12, padding: "0 10px" }}
              title="Test flood detection and dynamic detour"
            >
              <RefreshCw size={13} />
              Flood Ahead
            </button>
          )}

          {/* Exit */}
          <button
            onClick={onExitNavigation}
            className="btn-outline"
            style={{ height: 34, padding: "0 12px", fontSize: 13 }}
          >
            End
          </button>
        </div>
      </div>
    </>
  );
}
