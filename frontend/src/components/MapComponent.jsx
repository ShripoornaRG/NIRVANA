import React, { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  BENGALURU_HUBS,
  BENGALURU_HOSPITALS,
  FLOOD_HOTSPOTS,
  BENGALURU_LAKES,
  CITY_BOUNDS,
} from "../data/bengaluruData";
import { ROAD_EDGES } from "../utils/routing";

function MapComponent({
  theme,
  userLocation,
  activeRoute,
  alternativeRoute,
  visibleLayers,
  incidents,
  onSelectHospital,
  onSetStartLocation,
  onSetDropLocation,
  onUpvoteIncident,
  navigationActive,
  navLocation,
}) {
  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const tileLayerRef = useRef(null);
  const userMarkerRef = useRef(null);
  const navMarkerRef = useRef(null);

  const streetsGroupRef = useRef(null);
  const routesGroupRef = useRef(null);
  const hospitalsGroupRef = useRef(null);
  const hotspotsGroupRef = useRef(null);
  const lakesGroupRef = useRef(null);
  const incidentsGroupRef = useRef(null);

  // Store callbacks in refs so effects NEVER re-run when callbacks change
  const callbacksRef = useRef({});
  callbacksRef.current = {
    onSelectHospital,
    onSetStartLocation,
    onSetDropLocation,
    onUpvoteIncident,
  };

  // 1. Initialize Map ONCE on mount (Empty dependency array)
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: CITY_BOUNDS.center,
      zoom: 12,
      minZoom: 10,
      maxZoom: 18,
      zoomControl: false,
      maxBounds: [
        [CITY_BOUNDS.latMin - 0.08, CITY_BOUNDS.lonMin - 0.08],
        [CITY_BOUNDS.latMax + 0.08, CITY_BOUNDS.lonMax + 0.08],
      ],
    });

    L.control.zoom({ position: "bottomright" }).addTo(map);

    // Initialize Tile Layer ONCE
    const osmUrl = "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";
    const tiles = L.tileLayer(osmUrl, {
      subdomains: ["a", "b", "c"],
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
      crossOrigin: true,
    }).addTo(map);

    tiles.on("tileerror", (err) => {
      if (err.tile && !err.tile._fallback) {
        err.tile._fallback = true;
        err.tile.src = `https://a.basemaps.cartocdn.com/rastertiles/voyager/${err.coords.z}/${err.coords.x}/${err.coords.y}.png`;
      }
    });

    tileLayerRef.current = tiles;

    // Create persistent layer groups
    streetsGroupRef.current = L.layerGroup().addTo(map);
    routesGroupRef.current = L.layerGroup().addTo(map);
    hospitalsGroupRef.current = L.layerGroup().addTo(map);
    hotspotsGroupRef.current = L.layerGroup().addTo(map);
    lakesGroupRef.current = L.layerGroup().addTo(map);
    incidentsGroupRef.current = L.layerGroup().addTo(map);

    // Interactive Map Click (Pick Start or Drop)
    map.on("click", (e) => {
      const popupContent = document.createElement("div");
      popupContent.style.minWidth = "180px";
      popupContent.innerHTML = `
        <div style="font-size: 13px;">
          <b style="color: #202124;">📍 Selected Location</b>
          <div style="font-size: 11px; color: #5f6368; margin-bottom: 8px;">
            ${e.latlng.lat.toFixed(4)}, ${e.latlng.lng.toFixed(4)}
          </div>
          <div style="display: flex; flex-direction: column; gap: 6px;">
            <button id="btn-set-drop" style="background: #1a73e8; color: white; border: none; padding: 7px 12px; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 6px;">
              🔴 Set as Drop Location
            </button>
            <button id="btn-set-start" style="background: #1e8e3e; color: white; border: none; padding: 7px 12px; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 6px;">
              🟢 Set as Start Location
            </button>
          </div>
        </div>
      `;

      const popup = L.popup().setLatLng(e.latlng).setContent(popupContent).openOn(map);

      setTimeout(() => {
        const btnDrop = document.getElementById("btn-set-drop");
        const btnStart = document.getElementById("btn-set-start");
        if (btnDrop) {
          btnDrop.onclick = () => {
            callbacksRef.current.onSetDropLocation?.(e.latlng);
            map.closePopup();
          };
        }
        if (btnStart) {
          btnStart.onclick = () => {
            callbacksRef.current.onSetStartLocation?.(e.latlng);
            map.closePopup();
          };
        }
      }, 50);
    });

    // Ensure map container renders properly
    setTimeout(() => map.invalidateSize(), 100);
    setTimeout(() => map.invalidateSize(), 500);

    const handleResize = () => map.invalidateSize();
    window.addEventListener("resize", handleResize);

    mapRef.current = map;

    return () => {
      window.removeEventListener("resize", handleResize);
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []); // Strictly empty dependency array so map is NEVER recreated

  // 2. Handle Theme Toggle (Pure CSS toggle - no map or tile re-creation)
  useEffect(() => {
    if (!tileLayerRef.current) return;
    const container = tileLayerRef.current.getContainer();
    if (container) {
      if (theme === "dark") {
        container.classList.add("dark-map-tiles");
      } else {
        container.classList.remove("dark-map-tiles");
      }
    }
  }, [theme]);

  // 3. Render Bengaluru Street & Arterial Network
  useEffect(() => {
    const group = streetsGroupRef.current;
    if (!group) return;
    group.clearLayers();

    const hubsMap = Object.fromEntries(BENGALURU_HUBS.map((h) => [h.id, h]));

    for (const edge of ROAD_EDGES) {
      const u = hubsMap[edge.u];
      const v = hubsMap[edge.v];
      if (!u || !v) continue;

      const isHighRisk = edge.risk >= 0.65;
      const roadColor = isHighRisk ? "#d93025" : theme === "dark" ? "#4a5568" : "#94a3b8";

      const line = L.polyline(
        [
          [u.lat, u.lon],
          [v.lat, v.lon],
        ],
        {
          color: roadColor,
          weight: isHighRisk ? 4 : 2.5,
          opacity: isHighRisk ? 0.75 : 0.45,
          dashArray: isHighRisk ? "6, 6" : undefined,
        }
      ).addTo(group);

      line.bindTooltip(
        `<b>${edge.name}</b><br/>${edge.dist} km • ${isHighRisk ? "⚠️ Flood Hazard Zone" : "Corridor"}`,
        { sticky: true }
      );
    }

    for (const hub of BENGALURU_HUBS) {
      const circle = L.circleMarker([hub.lat, hub.lon], {
        radius: hub.floodProne ? 5 : 4,
        color: hub.floodProne ? "#d93025" : "#1a73e8",
        fillColor: hub.floodProne ? "#f28b82" : "#8ab4f8",
        fillOpacity: 0.8,
        weight: 1.5,
      }).addTo(group);

      circle.bindTooltip(`<b>${hub.name}</b>${hub.floodProne ? " ⚠️ (Flood Prone)" : ""}`, {
        direction: "top",
      });
    }
  }, [theme]);

  // 4. User Location Marker (When not actively navigating)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !userLocation) return;

    if (userMarkerRef.current) {
      map.removeLayer(userMarkerRef.current);
      userMarkerRef.current = null;
    }

    if (!navigationActive) {
      const icon = L.divIcon({
        className: "custom-user-marker",
        html: `<div class="user-location-marker"></div>`,
        iconSize: [20, 20],
        iconAnchor: [10, 10],
      });

      const marker = L.marker([userLocation.lat, userLocation.lon], { icon }).addTo(map);
      marker.bindPopup(`<b>Your Location</b><br/>Bengaluru GPS`);
      userMarkerRef.current = marker;
    }
  }, [userLocation, navigationActive]);

  // 5. Active Navigation Chevron Arrow (Direct Marker update - NO map tear down or heavy animation)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (!navigationActive || !navLocation) {
      if (navMarkerRef.current) {
        map.removeLayer(navMarkerRef.current);
        navMarkerRef.current = null;
      }
      return;
    }

    const { position, heading = 0 } = navLocation;
    if (!position || position.length < 2) return;

    const arrowHtml = `
      <div class="nav-arrow-wrapper" style="transform: rotate(${Math.round(heading)}deg);">
        <div class="nav-arrow-pulse"></div>
        <div class="nav-arrow-body">
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none">
            <path d="M12 2L3 21L12 17L21 21L12 2Z" fill="#1a73e8" stroke="#ffffff" stroke-width="2.2" stroke-linejoin="round" />
          </svg>
        </div>
      </div>
    `;

    const icon = L.divIcon({
      className: "nav-arrow-marker",
      html: arrowHtml,
      iconSize: [36, 36],
      iconAnchor: [18, 18],
    });

    if (navMarkerRef.current) {
      navMarkerRef.current.setLatLng(position);
      navMarkerRef.current.setIcon(icon);
    } else {
      const marker = L.marker(position, { icon, zIndexOffset: 1000 }).addTo(map);
      navMarkerRef.current = marker;
    }

    // Gentle pan without interrupting Leaflet tile render engine
    const bounds = map.getBounds();
    const latLng = L.latLng(position[0], position[1]);
    if (!bounds.contains(latLng)) {
      map.setView(position, map.getZoom(), { animate: false });
    }
  }, [navigationActive, navLocation]);

  // 6. Active Routes Polyline Layer
  useEffect(() => {
    const routesGroup = routesGroupRef.current;
    if (!routesGroup) return;
    routesGroup.clearLayers();

    if (alternativeRoute?.coordinates && alternativeRoute.coordinates.length > 1) {
      L.polyline(alternativeRoute.coordinates, {
        color: "#ea4335",
        weight: 5,
        opacity: 0.65,
        dashArray: "8, 8",
        lineCap: "round",
      }).addTo(routesGroup);
    }

    if (activeRoute?.coordinates && activeRoute.coordinates.length > 1) {
      const routeColor = activeRoute.mode === "safe" ? "#1a73e8" : "#ea4335";

      // Border outline
      L.polyline(activeRoute.coordinates, {
        color: theme === "dark" ? "#0d2b45" : "#c6dafc",
        weight: 10,
        opacity: 0.85,
        lineCap: "round",
      }).addTo(routesGroup);

      // Main line
      const mainPoly = L.polyline(activeRoute.coordinates, {
        color: routeColor,
        weight: 6,
        opacity: 1.0,
        lineCap: "round",
      }).addTo(routesGroup);

      const startCoord = activeRoute.coordinates[0];
      const endCoord = activeRoute.coordinates[activeRoute.coordinates.length - 1];

      const startIcon = L.divIcon({
        className: "start-pin",
        html: `<div style="background:#1e8e3e; color:white; border-radius:50%; width:24px; height:24px; display:flex; align-items:center; justify-content:center; font-weight:bold; font-size:12px; border:2px solid white; box-shadow:0 2px 6px rgba(0,0,0,0.35);">🟢</div>`,
        iconSize: [24, 24],
        iconAnchor: [12, 12],
      });

      const endIcon = L.divIcon({
        className: "end-pin",
        html: `<div style="background:#d93025; color:white; border-radius:50%; width:24px; height:24px; display:flex; align-items:center; justify-content:center; font-weight:bold; font-size:12px; border:2px solid white; box-shadow:0 2px 6px rgba(0,0,0,0.35);">🔴</div>`,
        iconSize: [24, 24],
        iconAnchor: [12, 12],
      });

      L.marker(startCoord, { icon: startIcon }).addTo(routesGroup);
      L.marker(endCoord, { icon: endIcon }).addTo(routesGroup);

      if (!navigationActive && mapRef.current) {
        mapRef.current.fitBounds(mainPoly.getBounds(), { padding: [60, 60] });
      }
    }
  }, [activeRoute, alternativeRoute, theme, navigationActive]);

  // 7. Emergency Hospitals Layer
  useEffect(() => {
    const group = hospitalsGroupRef.current;
    if (!group) return;
    group.clearLayers();

    if (!visibleLayers.hospitals) return;

    for (const hosp of BENGALURU_HOSPITALS) {
      const icon = L.divIcon({
        className: "hospital-pin",
        html: `<div style="background:#d93025; color:white; border-radius:8px; width:26px; height:26px; display:flex; align-items:center; justify-content:center; font-weight:bold; font-size:15px; border:2px solid white; box-shadow:0 2px 8px rgba(217,48,37,0.4);">+</div>`,
        iconSize: [26, 26],
        iconAnchor: [13, 13],
      });

      const marker = L.marker([hosp.lat, hosp.lon], { icon }).addTo(group);
      marker.bindPopup(`
        <div style="font-size: 13px; min-width: 180px;">
          <b style="color: #d93025; font-size: 14px;">🏥 ${hosp.name}</b><br/>
          <span style="color: #5f6368;">${hosp.type}</span><br/>
          <div style="margin-top: 6px; font-weight: 500;">
            Beds: ~${hosp.beds} | Ambulance: 108
          </div>
          <button id="hosp-btn-${hosp.id}" style="margin-top: 8px; width: 100%; background: #1a73e8; color: white; border: none; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 500;">
            Route to Hospital
          </button>
        </div>
      `);

      marker.on("popupopen", () => {
        const btn = document.getElementById(`hosp-btn-${hosp.id}`);
        if (btn) {
          btn.onclick = () => callbacksRef.current.onSelectHospital?.(hosp);
        }
      });
    }
  }, [visibleLayers.hospitals]);

  // 8. Flood Hotspots Layer
  useEffect(() => {
    const group = hotspotsGroupRef.current;
    if (!group) return;
    group.clearLayers();

    if (!visibleLayers.hotspots) return;

    for (const spot of FLOOD_HOTSPOTS) {
      const icon = L.divIcon({
        className: "flood-hotspot-pin",
        html: `<div style="background:#ea4335; color:white; border-radius:50%; width:22px; height:22px; display:flex; align-items:center; justify-content:center; font-size:12px; border:2px solid white; box-shadow:0 2px 6px rgba(0,0,0,0.3);">⚠️</div>`,
        iconSize: [22, 22],
        iconAnchor: [11, 11],
      });

      const marker = L.marker([spot.lat, spot.lon], { icon }).addTo(group);
      marker.bindPopup(`
        <div style="font-size: 13px;">
          <b style="color: #ea4335;">⚠️ Flood Prone Hotspot</b><br/>
          <b>${spot.name}</b><br/>
          <span style="color: #ea4335; font-weight: 600;">${spot.severity}</span><br/>
          <span style="color: #5f6368;">Zone: ${spot.zone}</span>
        </div>
      `);
    }
  }, [visibleLayers.hotspots]);

  // 9. Lakes Layer
  useEffect(() => {
    const group = lakesGroupRef.current;
    if (!group) return;
    group.clearLayers();

    if (!visibleLayers.lakes) return;

    for (const lake of BENGALURU_LAKES) {
      const circle = L.circle([lake.lat, lake.lon], {
        radius: lake.radius,
        color: "#0288d1",
        fillColor: "#29b6f6",
        fillOpacity: 0.35,
        weight: 2,
      }).addTo(group);

      circle.bindPopup(`<b>💧 ${lake.name}</b><br/>Water body buffer zone`);
    }
  }, [visibleLayers.lakes]);

  // 10. Crowdsourced Incidents Layer
  useEffect(() => {
    const group = incidentsGroupRef.current;
    if (!group) return;
    group.clearLayers();

    if (!visibleLayers.incidents) return;

    for (const inc of incidents) {
      const iconEmoji =
        inc.type === "tree"
          ? "🌳"
          : inc.type === "flood"
          ? "🌊"
          : inc.type === "drain"
          ? "🕳️"
          : "🚧";

      const bgColor = inc.type === "tree" ? "#f29900" : inc.type === "flood" ? "#d93025" : "#e37400";

      const icon = L.divIcon({
        className: "incident-pin",
        html: `<div style="background:${bgColor}; color:white; border-radius:50%; width:28px; height:28px; display:flex; align-items:center; justify-content:center; font-size:15px; border:2px solid white; box-shadow:0 2px 8px rgba(0,0,0,0.35);">${iconEmoji}</div>`,
        iconSize: [28, 28],
        iconAnchor: [14, 14],
      });

      const marker = L.marker([inc.lat, inc.lon], { icon }).addTo(group);
      marker.bindPopup(`
        <div style="font-size: 13px; min-width: 200px;">
          <div style="display: flex; align-items: center; gap: 6px; margin-bottom: 4px;">
            <span style="font-size: 16px;">${iconEmoji}</span>
            <b style="color: ${bgColor}; font-size: 13px;">${inc.title}</b>
          </div>
          <div style="color: #5f6368; font-size: 12px; margin-bottom: 6px;">
            📍 ${inc.locationName}<br/>
            🕒 Reported ${inc.reportedAt}
          </div>
          <div style="background: #f1f3f4; padding: 6px 8px; border-radius: 6px; font-size: 12px; margin-bottom: 8px;">
            <b>Status:</b> ${inc.status} (${inc.severity} Severity)
          </div>
          <button id="upvote-btn-${inc.id}" style="width: 100%; background: #1e8e3e; color: white; border: none; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 6px;">
            <span>👍 Still There (${inc.upvotes} Confirmations)</span>
          </button>
        </div>
      `);

      marker.on("popupopen", () => {
        const btn = document.getElementById(`upvote-btn-${inc.id}`);
        if (btn) {
          btn.onclick = () => callbacksRef.current.onUpvoteIncident?.(inc.id);
        }
      });
    }
  }, [visibleLayers.incidents, incidents]);

  return <div ref={mapContainerRef} className="map-canvas" />;
}

export default React.memo(MapComponent);
