import React, { useMemo } from "react";
import MapPanel from "./MapPanel.jsx";

export default function LiveMapCard({
  center,
  vehicles,
  selectedId,
  onSelect,
  transportMode,
  setTransportMode,
  routeMode,
  routeQuery,
  onShowAllRoutes,
  onShowSelectedRoute,
}) {
  const modes = useMemo(
    () => [
      { key: "car", label: "Car 🚗" },
      
    ],
    []
  );

  return (
    <div className="card glass mapCard mapCard--center">
      <div className="card__head">
        <div>
          <div className="card__title">Live Map</div>
          <div className="muted">
            Center: {center?.[0]?.toFixed?.(4)}, {center?.[1]?.toFixed?.(4)}
            <span className="dot" />
            Vehicles: {vehicles?.length ?? 0}
            <span className="dot" />
            RouteMode: {routeMode}
          </div>
        </div>

        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <select className="select" value={transportMode} onChange={(e) => setTransportMode(e.target.value)}>
            {modes.map((m) => (
              <option key={m.key} value={m.key}>
                {m.label}
              </option>
            ))}
          </select>

          <button className="btn btn--ghost btn--small" onClick={onShowAllRoutes}>
            All Routes
          </button>
          <button className="btn btn--ghost btn--small" onClick={onShowSelectedRoute}>
            Selected
          </button>
        </div>
      </div>

      <MapPanel
        center={center}
        vehicles={vehicles}
        selectedId={selectedId}
        onSelect={onSelect}
        routeMode={routeMode}
        transportMode={transportMode}
        routeQuery={routeQuery}
      />
    </div>
  );
}
