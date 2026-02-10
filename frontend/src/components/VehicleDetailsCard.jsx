import React, { useMemo } from "react";

export default function VehicleDetailsCard({ vehicle, transportMode }) {
  const speed = useMemo(() => {
    if (!vehicle) return null;
    const s =
      vehicle.speed ??
      vehicle.telemetry?.speed ??
      vehicle.telemetry?.speedKmh ??
      vehicle.speedKmh;
    const n = Number(s);
    return Number.isFinite(n) ? Math.max(0, Math.round(n)) : null;
  }, [vehicle]);

  const status = useMemo(() => {
    if (!vehicle) return "—";
    if (speed === null) return "—";
    return speed <= 0 ? "Stopped" : "Moving";
  }, [vehicle, speed]);

  const coords = useMemo(() => {
    const lat =
      vehicle?.telemetry?.lat ?? vehicle?.lat ?? null;
    const lon =
      vehicle?.telemetry?.lon ?? vehicle?.lon ?? null;

    const latNum = Number(lat);
    const lonNum = Number(lon);

    return {
      lat: Number.isFinite(latNum) ? latNum.toFixed(5) : "—",
      lon: Number.isFinite(lonNum) ? lonNum.toFixed(5) : "—",
    };
  }, [vehicle]);

  // If your backend sends a timestamp (recommended), use it.
  // Else show "Live".
  const updatedLabel = useMemo(() => {
    const t = vehicle?.telemetry?.ts || vehicle?.telemetry?.updatedAt || vehicle?.updatedAt;
    if (!t) return "Live";
    try {
      return new Date(t).toLocaleTimeString();
    } catch {
      return "Live";
    }
  }, [vehicle]);

  const typeLabel = useMemo(() => {
    return vehicle?.mode || transportMode || "car";
  }, [vehicle, transportMode]);

  return (
    <div className="card">
      <div className="card__titleRow">
        <div>
          <div className="card__title">Selected Vehicle</div>
          <div className="muted">Real-time telemetry</div>
        </div>
        <div className="avatarBlob" />
      </div>

      <div className="muted" style={{ marginTop: 10 }}>
        ID: <b>{vehicle?.id || "—"}</b> • Driver: <b>—</b> • Type: <b>{typeLabel}</b>
      </div>

      <div className="statGrid" style={{ marginTop: 12 }}>
        {/* Speed */}
        <div className="statBox">
          <div className="muted">Speed</div>
          <div className="statValue">{speed === null ? "—" : `${speed} km/h`}</div>
        </div>

        {/* Status */}
        <div className="statBox">
          <div className="muted">Status</div>
          <div className="statValue">{status}</div>
        </div>
      </div>

      <div className="muted" style={{ marginTop: 10 }}>
        Updated: <b>{updatedLabel}</b>
      </div>

      <div className="locationBox" style={{ marginTop: 12 }}>
        <div className="muted">Location</div>
        <div className="locationValue">
          Lat: {coords.lat} | Lon: {coords.lon}
        </div>
      </div>
    </div>
  );
}
