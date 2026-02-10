import React, { useEffect, useMemo, useRef, useState } from "react";
import { MapContainer, TileLayer, Marker, Popup, Polyline, CircleMarker } from "react-leaflet";
import L from "leaflet";

import marker2x from "leaflet/dist/images/marker-icon-2x.png";
import marker1x from "leaflet/dist/images/marker-icon.png";
import shadow from "leaflet/dist/images/marker-shadow.png";

delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: marker2x,
  iconUrl: marker1x,
  shadowUrl: shadow,
});

const lerp = (a, b, t) => a + (b - a) * t;

export default function MapPanel({
  center = [48.7758, 9.1829],
  vehicles = [],
  selectedId = null,
  onSelect = () => {},
  routeMode = "ALL",
  transportMode = "car",
}) {
  const [smooth, setSmooth] = useState({});
  const historyRef = useRef({}); // { id: [[lat,lon], ...] }

  const targets = useMemo(() => {
    const m = {};
    for (const v of vehicles) {
      const t = v.telemetry || v;
      const lat = Number(t.lat ?? t.latitude);
      const lon = Number(t.lon ?? t.longitude);
      if (Number.isFinite(lat) && Number.isFinite(lon)) m[v.id] = [lat, lon];
    }
    return m;
  }, [vehicles]);

  useEffect(() => {
    setSmooth((prev) => {
      const next = { ...prev };
      for (const id of Object.keys(targets)) if (!next[id]) next[id] = targets[id];
      return next;
    });
  }, [targets]);

  // Smooth animation loop
  useEffect(() => {
    let raf = 0;
    const tick = () => {
      setSmooth((prev) => {
        const next = { ...prev };
        for (const id of Object.keys(targets)) {
          const cur = prev[id] || targets[id];
          const tar = targets[id];
          next[id] = [lerp(cur[0], tar[0], 0.12), lerp(cur[1], tar[1], 0.12)];
        }
        return next;
      });
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [targets]);

  // Update history for selected polyline
  useEffect(() => {
    for (const [id, pos] of Object.entries(smooth)) {
      if (!historyRef.current[id]) historyRef.current[id] = [];
      const arr = historyRef.current[id];
      const last = arr[arr.length - 1];
      if (!last || dist(last, pos) > 0.00008) {
        arr.push(pos);
        if (arr.length > 120) arr.shift();
      }
    }
  }, [smooth]);

  const selectedLine = useMemo(() => {
    if (!selectedId) return [];
    return historyRef.current[selectedId] || [];
  }, [selectedId, smooth]);

  return (
    <div className="mapFrame">
      <MapContainer center={center} zoom={13} style={{ height: "100%", width: "100%" }}>
        <TileLayer
    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
    attribution="&copy; OpenStreetMap contributors"
  />

        {routeMode === "SELECTED" && selectedLine.length > 1 && <Polyline positions={selectedLine} />}

        {vehicles.map((v) => {
          const pos = smooth[v.id];
          if (!pos) return null;
          const isSelected = v.id === selectedId;

          return (
            <React.Fragment key={v.id}>
              {isSelected && <CircleMarker center={pos} radius={18} pathOptions={{ opacity: 0.3 }} />}

              <Marker
                position={pos}
                eventHandlers={{
                  click: () => onSelect(v.id),
                }}
              >
                <Popup>
                  <div style={{ minWidth: 180 }}>
                    <div style={{ fontWeight: 900 }}>{v.label || v.name || v.id}</div>
                    <div className="muted">
                      Mode: {transportMode}
                      <br />
                      Lat: {pos[0].toFixed(5)}
                      <br />
                      Lon: {pos[1].toFixed(5)}
                    </div>
                  </div>
                </Popup>
              </Marker>
            </React.Fragment>
          );
        })}
      </MapContainer>
    </div>
  );
}

function dist(a, b) {
  const dx = a[0] - b[0];
  const dy = a[1] - b[1];
  return Math.sqrt(dx * dx + dy * dy);
}
