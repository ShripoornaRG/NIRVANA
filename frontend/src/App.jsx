import React, { useState, useEffect, useCallback, useRef } from "react";
import "./App.css";
import MapComponent from "./components/MapComponent";
import SearchBar from "./components/SearchBar";
import DirectionsPanel from "./components/DirectionsPanel";
import NavigationOverlay from "./components/NavigationOverlay";
import EmergencyModal from "./components/EmergencyModal";
import IncidentReportModal from "./components/IncidentReportModal";
import LayersModal from "./components/LayersModal";
import {
  BENGALURU_HUBS,
  INITIAL_USER_REPORTS,
  CITY_BOUNDS,
} from "./data/bengaluruData";
import {
  computeRoutes,
  findNearestHub,
  calculateBearing,
} from "./utils/routing";
import {
  Navigation,
  HeartPulse,
  AlertTriangle,
  Layers,
  Crosshair,
  Play,
  Radio,
  Eye,
} from "lucide-react";

export default function App() {
  // Theme: light | dark
  const [theme, setTheme] = useState("light");

  // User current location in Bengaluru (Defaults to Silk Board hub)
  const [userLocation, setUserLocation] = useState({
    lat: 12.9172,
    lon: 77.6229,
  });
  const [gpsStatus, setGpsStatus] = useState("Silk Board GPS");

  // Routing State
  const [startHubId, setStartHubId] = useState("19"); // Start: Kengeri Bus Terminal
  const [endHubId, setEndHubId] = useState("8"); // Drop: Bellandur Ecospace
  const [routes, setRoutes] = useState(null);
  const [selectedRouteType, setSelectedRouteType] = useState("safe"); // 'safe' | 'standard'
  const [navigationActive, setNavigationActive] = useState(false);
  const [navMode, setNavMode] = useState("preview"); // 'preview' | 'live_gps'
  const [isRerouted, setIsRerouted] = useState(false);

  // Live GPS Simulation / Preview State
  const [navCoordIndex, setNavCoordIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const [simSpeed, setSimSpeed] = useState(1);

  // Modals & Panels State
  const [showDirections, setShowDirections] = useState(false);
  const [showEmergency, setShowEmergency] = useState(false);
  const [showIncidentModal, setShowIncidentModal] = useState(false);
  const [showLayersModal, setShowLayersModal] = useState(false);

  // Map Layers Visibility
  const [visibleLayers, setVisibleLayers] = useState({
    hotspots: true,
    hospitals: true,
    incidents: true,
    lakes: true,
  });

  // Crowdsourced Incidents State
  const [incidents, setIncidents] = useState(INITIAL_USER_REPORTS);

  // Weather State
  const [weather, setWeather] = useState({
    temp: 24,
    summary: "Rain expected in 15m (78%)",
    rainChance: 78,
  });

  // Calculate routes whenever start/end or incidents change
  useEffect(() => {
    let isMounted = true;
    computeRoutes(startHubId, endHubId, incidents).then((computed) => {
      if (isMounted && computed) {
        setRoutes(computed);
      }
    });
    return () => {
      isMounted = false;
    };
  }, [startHubId, endHubId, incidents]);

  // Set theme attribute
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  // Request browser geolocation once on load
  const requestCurrentLocation = useCallback(() => {
    if (navigator.geolocation) {
      setGpsStatus("Locating device...");
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const lat = pos.coords.latitude;
          const lon = pos.coords.longitude;
          if (
            lat >= CITY_BOUNDS.latMin &&
            lat <= CITY_BOUNDS.latMax &&
            lon >= CITY_BOUNDS.lonMin &&
            lon <= CITY_BOUNDS.lonMax
          ) {
            setUserLocation({ lat, lon });
            const near = findNearestHub(lat, lon);
            setStartHubId(near.id);
            setGpsStatus(`GPS: ${near.name}`);
          } else {
            setGpsStatus("Silk Board, Bengaluru");
          }
        },
        () => {
          setGpsStatus("Silk Board, Bengaluru");
        },
        { enableHighAccuracy: true, timeout: 8000 }
      );
    } else {
      setGpsStatus("Silk Board, Bengaluru");
    }
  }, []);

  useEffect(() => {
    requestCurrentLocation();
  }, [requestCurrentLocation]);

  // Active Route
  const activeRoute =
    selectedRouteType === "safe" ? routes?.safeRoute : routes?.standardRoute;
  const alternativeRoute =
    selectedRouteType === "safe" ? routes?.standardRoute : routes?.safeRoute;

  // Real-time Device GPS Watcher (When in 'live_gps' mode)
  useEffect(() => {
    if (!navigationActive || navMode !== "live_gps") return;

    if (navigator.geolocation) {
      const watchId = navigator.geolocation.watchPosition(
        (pos) => {
          const lat = pos.coords.latitude;
          const lon = pos.coords.longitude;
          setUserLocation({ lat, lon });
        },
        (err) => {
          console.warn("GPS watch error:", err);
        },
        { enableHighAccuracy: true, maximumAge: 2000, timeout: 5000 }
      );

      return () => navigator.geolocation.clearWatch(watchId);
    }
  }, [navigationActive, navMode]);

  // Trip Preview Simulation Loop (When in 'preview' mode)
  useEffect(() => {
    if (
      !navigationActive ||
      navMode !== "preview" ||
      isPaused ||
      !activeRoute?.coordinates
    )
      return;

    const coords = activeRoute.coordinates;
    if (coords.length < 2) return;

    const intervalMs = Math.max(90, Math.round(280 / simSpeed));
    const timer = setInterval(() => {
      setNavCoordIndex((prev) => {
        const nextIndex = prev + 1;
        if (nextIndex >= coords.length) {
          clearInterval(timer);
          return prev;
        }
        return nextIndex;
      });
    }, intervalMs);

    return () => clearInterval(timer);
  }, [navigationActive, navMode, isPaused, simSpeed, activeRoute]);

  // Compute live navigation coordinates, heading, and step instructions
  const coords = activeRoute?.coordinates || [];
  let currCoord, nextCoord, heading, currentStep, distToNextStep, remainingKm, remainingMins, speed;

  if (navMode === "live_gps") {
    // In Live GPS Mode: Static if you are at your desk, moves when you physically move!
    currCoord = [userLocation.lat, userLocation.lon];
    const destinationCoord = coords[coords.length - 1] || currCoord;
    nextCoord = coords[1] || destinationCoord;
    heading = calculateBearing(currCoord[0], currCoord[1], nextCoord[0], nextCoord[1]);
    currentStep = activeRoute?.steps?.[0] || null;
    distToNextStep = currentStep?.distM || 300;
    remainingKm = activeRoute?.distanceKm || "0";
    remainingMins = activeRoute?.durationMins || 0;
    speed = 0; // Device is static
  } else {
    // In Trip Preview Mode: Simulates following the highway path
    const safeCoordIndex = Math.min(navCoordIndex, Math.max(0, coords.length - 1));
    currCoord = coords[safeCoordIndex] || [userLocation.lat, userLocation.lon];
    nextCoord = coords[Math.min(safeCoordIndex + 1, Math.max(0, coords.length - 1))] || currCoord;
    heading = calculateBearing(currCoord[0], currCoord[1], nextCoord[0], nextCoord[1]);

    const totalSteps = activeRoute?.steps?.length || 1;
    const progressRatio = coords.length > 1 ? safeCoordIndex / (coords.length - 1) : 0;
    const stepIdx = Math.min(Math.floor(progressRatio * totalSteps), totalSteps - 1);
    currentStep = activeRoute?.steps?.[stepIdx] || null;

    const totalKm = parseFloat(activeRoute?.distanceKm || "10");
    remainingKm = Math.max(0, totalKm * (1 - progressRatio)).toFixed(1);
    remainingMins = Math.max(
      1,
      Math.round((activeRoute?.durationMins || 20) * (1 - progressRatio))
    );

    distToNextStep = currentStep
      ? Math.max(
        25,
        Math.round(
          (currentStep.distM || 400) * (1 - (progressRatio * totalSteps - stepIdx))
        )
      )
      : 200;
    speed = Math.round(38 * simSpeed);
  }

  const navLocation = {
    position: currCoord,
    heading,
    speed,
    currentStep,
    distToNextStep,
    remainingKm,
    remainingMins,
  };

  // Start Navigation Handlers
  const handleStartNavigation = useCallback((mode = "preview") => {
    setNavMode(mode);
    setNavCoordIndex(0);
    setIsPaused(false);
    setNavigationActive(true);
    setShowDirections(false);
  }, []);

  const handleExitNavigation = useCallback(() => {
    setNavigationActive(false);
    setIsRerouted(false);
    setNavCoordIndex(0);
  }, []);

  const handleToggleNavMode = useCallback(() => {
    setNavMode((prev) => (prev === "preview" ? "live_gps" : "preview"));
  }, []);

  const handleNextStep = useCallback(() => {
    if (!activeRoute?.coordinates) return;
    const stepJump = Math.round(activeRoute.coordinates.length / (activeRoute.steps?.length || 5));
    setNavCoordIndex((prev) =>
      Math.min(activeRoute.coordinates.length - 1, prev + stepJump)
    );
  }, [activeRoute]);

  const handlePrevStep = useCallback(() => {
    if (!activeRoute?.coordinates) return;
    const stepJump = Math.round(activeRoute.coordinates.length / (activeRoute.steps?.length || 5));
    setNavCoordIndex((prev) => Math.max(0, prev - stepJump));
  }, [activeRoute]);

  // Handlers wrapped in useCallback
  const handleSelectHub = useCallback((hub) => {
    setEndHubId(hub.id);
  }, []);

  const handleSetDropLocation = useCallback((latlng) => {
    const nearest = findNearestHub(latlng.lat, latlng.lng);
    setEndHubId(nearest.id);
  }, []);

  const handleSetStartLocation = useCallback((latlng) => {
    const nearest = findNearestHub(latlng.lat, latlng.lng);
    setStartHubId(nearest.id);
    setUserLocation({ lat: latlng.lat, lon: latlng.lng });
    setGpsStatus(`Start: ${nearest.name}`);
  }, []);

  const handleSelectHospital = useCallback(
    (hosp) => {
      const startHub = findNearestHub(userLocation.lat, userLocation.lon);
      const endHub = findNearestHub(hosp.lat, hosp.lon);
      setStartHubId(startHub.id);
      setEndHubId(endHub.id);
      setSelectedRouteType("safe");
      setShowEmergency(false);
      handleStartNavigation("preview");
    },
    [userLocation, handleStartNavigation]
  );

  const handleTriggerReroute = useCallback(async () => {
    setIsRerouted(true);
    const newHazard = {
      id: `hazard-${Date.now()}`,
      type: "flood",
      title: "Flash Flood (>2.5 ft) Blockage Ahead",
      locationName: "Silk Board Underpass Hazard",
      lat: 12.9172,
      lon: 77.6229,
      reportedAt: "Just now",
      upvotes: 36,
      status: "Immediate Hazard",
      severity: "Critical",
      blocksRoad: true,
    };
    const updatedIncidents = [newHazard, ...incidents];
    setIncidents(updatedIncidents);

    const updatedRoutes = await computeRoutes(startHubId, endHubId, updatedIncidents);
    if (updatedRoutes) {
      setRoutes(updatedRoutes);
      setSelectedRouteType("safe");
    }
  }, [incidents, startHubId, endHubId]);

  const handleAddIncident = useCallback((newReport) => {
    setIncidents((prev) => [newReport, ...prev]);
  }, []);

  const handleUpvoteIncident = useCallback((id) => {
    setIncidents((prev) =>
      prev.map((inc) => (inc.id === id ? { ...inc, upvotes: inc.upvotes + 1 } : inc))
    );
  }, []);

  const currentHubName =
    BENGALURU_HUBS.find((h) => h.id === startHubId)?.name || "Current Location";
  const dropHubName =
    BENGALURU_HUBS.find((h) => h.id === endHubId)?.name || "Choose Drop Location";

  return (
    <div className="app-container" data-theme={theme}>
      {/* Fullscreen Map Canvas */}
      <MapComponent
        theme={theme}
        userLocation={userLocation}
        activeRoute={activeRoute}
        alternativeRoute={alternativeRoute}
        visibleLayers={visibleLayers}
        incidents={incidents}
        onSelectHospital={handleSelectHospital}
        onSetStartLocation={handleSetStartLocation}
        onSetDropLocation={handleSetDropLocation}
        onUpvoteIncident={handleUpvoteIncident}
        navigationActive={navigationActive}
        navLocation={navLocation}
      />

      {/* Top Floating Search Bar (When not navigating) */}
      {!navigationActive && (
        <>
          <SearchBar
            onSelectHub={handleSelectHub}
            onOpenDirections={() => setShowDirections(true)}
            theme={theme}
            onToggleTheme={() => setTheme(theme === "light" ? "dark" : "light")}
            weather={weather}
          />

          {/* Quick Action Chips Bar */}
          <div className="quick-chips-bar">
            {/* 1-Tap Emergency Button */}
            <button
              className="chip emergency"
              onClick={() => setShowEmergency(true)}
              title="1-Tap Instant Emergency Services (No Typing Needed)"
            >
              <HeartPulse size={16} />
              Emergency Nearby
            </button>

            {/* 1-Tap Report Button */}
            <button
              className="chip hazard"
              onClick={() => setShowIncidentModal(true)}
              title="Report Fallen Tree, Waterlogging or Traffic Disruption"
            >
              <AlertTriangle size={16} />
              Report Disruption
            </button>

            {/* GPS Recenter / Detect */}
            <button
              className="chip"
              onClick={requestCurrentLocation}
              title="Auto-detect current GPS location"
            >
              <Crosshair size={15} color="var(--g-blue)" />
              {gpsStatus.slice(0, 24)}
            </button>

            {/* Route Planner Toggle */}
            <button
              className={`chip ${showDirections ? "active" : ""}`}
              onClick={() => setShowDirections(!showDirections)}
            >
              <Navigation size={16} />
              Route Planner
            </button>
          </div>
        </>
      )}

      {/* Floating Action Buttons (Right Side) */}
      {!navigationActive && (
        <div className="fab-container">
          <button
            className="fab emergency-fab"
            onClick={() => setShowEmergency(true)}
            title="1-Tap Emergency Services Nearby"
          >
            <HeartPulse size={24} />
          </button>

          <button
            className="fab"
            onClick={() => setShowIncidentModal(true)}
            title="Crowdsource Disruption"
          >
            <AlertTriangle size={20} color="var(--g-amber)" />
          </button>

          <button
            className="fab"
            onClick={() => setShowLayersModal(!showLayersModal)}
            title="Toggle Map Layers"
          >
            <Layers size={20} />
          </button>

          <button
            className="fab"
            onClick={requestCurrentLocation}
            title="Detect My Location"
          >
            <Crosshair size={20} color="var(--g-blue)" />
          </button>
        </div>
      )}

      {/* Google Maps Route Summary Bar */}
      {!navigationActive && !showDirections && activeRoute && (
        <div className="gmaps-route-bar">
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
              <span style={{ color: "#1e8e3e", fontWeight: 700 }}>🟢 {currentHubName}</span>
              <span style={{ color: "var(--text-secondary)" }}>➔</span>
              <span style={{ color: "#d93025", fontWeight: 700 }}>🔴 {dropHubName}</span>
            </div>
            <span
              style={{
                fontSize: 11,
                fontWeight: 700,
                color: activeRoute.riskScore === 0 ? "var(--g-green)" : "var(--g-amber)",
                background:
                  activeRoute.riskScore === 0 ? "var(--g-green-subtle)" : "var(--g-amber-subtle)",
                padding: "2px 8px",
                borderRadius: 6,
              }}
            >
              {activeRoute.riskScore === 0 ? "✓ Flood-Safe" : `⚠️ Risk ${activeRoute.riskScore}%`}
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div>
              <span style={{ fontSize: 24, fontWeight: 700, color: "var(--g-green)" }}>
                {activeRoute.durationMins} min
              </span>
              <span
                style={{
                  fontSize: 14,
                  fontWeight: 500,
                  color: "var(--text-secondary)",
                  marginLeft: 8,
                }}
              >
                ({activeRoute.distanceKm} km)
              </span>
            </div>

            {/* Navigation Launch Buttons */}
            <div style={{ display: "flex", gap: 8 }}>
              {/* Trip Preview Drive */}
              <button
                className="btn-start-nav"
                onClick={() => handleStartNavigation("preview")}
                title="Preview the flood-safe route with simulated drive before leaving"
              >
                <Eye size={17} />
                Preview Drive
              </button>

              {/* Real-time Device GPS */}
              <button
                className="btn-outline"
                style={{
                  height: 44,
                  borderRadius: 24,
                  fontSize: 13,
                  fontWeight: 600,
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                }}
                onClick={() => handleStartNavigation("live_gps")}
                title="Track your actual physical device via GPS sensors"
              >
                <Radio size={15} color="#1a73e8" />
                Live GPS
              </button>
            </div>
          </div>

          <div style={{ display: "flex", gap: 8, marginTop: 2 }}>
            <button
              className="btn-outline"
              style={{ flex: 1, height: 34, fontSize: 12 }}
              onClick={() =>
                setSelectedRouteType(selectedRouteType === "safe" ? "standard" : "safe")
              }
            >
              {selectedRouteType === "safe" ? "Compare Direct Route" : "Switch to Safe Route"}
            </button>
            <button
              className="btn-outline"
              style={{ height: 34, fontSize: 12 }}
              onClick={() => setShowDirections(true)}
            >
              Route Details
            </button>
          </div>
        </div>
      )}

      {/* Directions & Route Planning Drawer */}
      {showDirections && !navigationActive && (
        <DirectionsPanel
          startHubId={startHubId}
          endHubId={endHubId}
          onSelectStart={setStartHubId}
          onSelectEnd={setEndHubId}
          onSwap={() => {
            const temp = startHubId;
            setStartHubId(endHubId);
            setEndHubId(temp);
          }}
          routes={routes}
          selectedRouteType={selectedRouteType}
          onSelectRouteType={setSelectedRouteType}
          onStartNavigation={() => handleStartNavigation("preview")}
          onClose={() => setShowDirections(false)}
        />
      )}

      {/* Active Navigation Header & Turn-by-Turn Banner */}
      {navigationActive && (
        <NavigationOverlay
          activeRoute={activeRoute}
          navLocation={navLocation}
          navMode={navMode}
          onToggleNavMode={handleToggleNavMode}
          onExitNavigation={handleExitNavigation}
          onTriggerReroute={handleTriggerReroute}
          isRerouted={isRerouted}
          isPaused={isPaused}
          onTogglePause={() => setIsPaused(!isPaused)}
          simSpeed={simSpeed}
          onChangeSimSpeed={() => {
            const speeds = [1, 2, 5];
            const nextIdx = (speeds.indexOf(simSpeed) + 1) % speeds.length;
            setSimSpeed(speeds[nextIdx]);
          }}
          onNextStep={handleNextStep}
          onPrevStep={handlePrevStep}
        />
      )}

      {/* 1-Tap Emergency Modal */}
      {showEmergency && (
        <EmergencyModal
          userLocation={userLocation}
          onSelectHospital={handleSelectHospital}
          onClose={() => setShowEmergency(false)}
        />
      )}

      {/* Crowdsourced Incident Reporting Modal */}
      {showIncidentModal && (
        <IncidentReportModal
          userLocation={userLocation}
          incidents={incidents}
          onAddIncident={handleAddIncident}
          onUpvoteIncident={handleUpvoteIncident}
          onClose={() => setShowIncidentModal(false)}
        />
      )}

      {/* Layers Modal */}
      {showLayersModal && (
        <LayersModal
          visibleLayers={visibleLayers}
          onToggleLayer={(key) =>
            setVisibleLayers((prev) => ({ ...prev, [key]: !prev[key] }))
          }
          onClose={() => setShowLayersModal(false)}
        />
      )}
    </div>
  );
}
