import React, { useEffect, useMemo, useState, useCallback } from "react";
import { socket } from "./socket";
import { api } from "./api";

// ✅ Keep each import only once
import VehicleListCard from "./ui/VehicleListCard.jsx";
import DashboardTopBar from "./ui/DashboardTopBar.jsx";

import LiveMapCard from "./components/LiveMapCard.jsx";
import VehicleDetailsCard from "./components/VehicleDetailsCard.jsx";
import TripHistoryCard from "./components/TripHistory.jsx"; 

export default function App() {
  const [vehicles, setVehicles] = useState([]);
  const [selectedId, setSelectedId] = useState(null);

  // Mode of transport
  const [transportMode, setTransportMode] = useState("car"); 

  // Route rendering control
  const [routeMode, setRouteMode] = useState("ALL"); 
  const [routeQuery, setRouteQuery] = useState({ from: "", to: "" });

  /**
   * Vehicle -> route_index mapping (used by your map routing)
   */
  const vehicleRouteMap = useMemo(() => {
    const map = {};
    vehicles.forEach((v, idx) => {
      map[v.id] = idx;
    });
    return map;
  }, [vehicles]);

  // Socket vehicles updates
  useEffect(() => {
    const onUpdate = (data) => {
      setVehicles(data);

      setSelectedId((prev) => {
        if (prev && data.some((v) => v.id === prev)) return prev;
        return data[0]?.id ?? null;
      });
    };

    socket.on("vehicles:update", onUpdate);
    return () => socket.off("vehicles:update", onUpdate);
  }, []);

  // Selected vehicle object
  const selected = useMemo(
    () => vehicles.find((v) => v.id === selectedId) || null,
    [vehicles, selectedId]
  );

  // Center map
  const center = useMemo(() => {
    const t = selected?.telemetry;
    if (t && Number.isFinite(t.lat) && Number.isFinite(t.lon)) return [t.lat, t.lon];

    if (selected && Number.isFinite(selected.lat) && Number.isFinite(selected.lon)) {
      return [selected.lat, selected.lon];
    }

    return [48.7758, 9.1829]; // Stuttgart fallback
  }, [selected]);

  // Auto switch to SELECTED route mode
  const handleSelectVehicle = useCallback((id) => {
    setSelectedId(id);
    setRouteMode("SELECTED");
  }, []);

  const onRouteFinderSubmit = useCallback((from, to) => {
    setRouteQuery({ from, to });
    setRouteMode("FROM_TO");
  }, []);

  const showAllRoutes = useCallback(() => setRouteMode("ALL"), []);
  const showSelectedRoute = useCallback(() => setRouteMode("SELECTED"), []);

  const modeLabel = useMemo(() => {
    const map = {
      car: "Car 🚗",
      
    };
    return map[transportMode] ?? transportMode;
  }, [transportMode]);

  return (
    <div className="dash">
      <div className="dash__container">
        <DashboardTopBar
          greeting="Good Afternoon"
          location="Stuttgart"
          temperature="9°C"
          selectedMode={modeLabel}
        />

        <div className="dash__grid">
          {/* LEFT */}
          <VehicleListCard
            vehicles={vehicles}
            selectedId={selectedId}
            onSelect={handleSelectVehicle}
            onManualTick={() => socket.emit("vehicles:tick")}
            transportMode={transportMode}
          />

          {/* MIDDLE */}
          <LiveMapCard
            center={center}
            vehicles={vehicles}
            selectedId={selectedId}
            onSelect={handleSelectVehicle}
            transportMode={transportMode}
            setTransportMode={setTransportMode}
            routeMode={routeMode}
            routeQuery={routeQuery}
            vehicleRouteMap={vehicleRouteMap}
            onShowAllRoutes={showAllRoutes}
            onShowSelectedRoute={showSelectedRoute}
            onRouteFinderSubmit={onRouteFinderSubmit}
          />

          {/* RIGHT COLUMN: Trip history first, then selected vehicle details below */}
          <div className="dash__rightCol">
            <TripHistoryCard selectedVehicleId={selectedId} />

            <VehicleDetailsCard vehicle={selected} transportMode={transportMode} />
          </div>
        </div>

        <div className="dash__footer muted">
          Selected mode: <b>{modeLabel}</b> • Routes: <b>{routeMode}</b> • Vehicles update via
          Socket.IO • Click marker/vehicle to switch to Selected Route
        </div>
      </div>
    </div>
  );
}
