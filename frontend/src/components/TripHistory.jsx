import React, { useEffect, useState } from "react";
import { fetchTrips } from "../api";

function fmt(iso) {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function TripHistoryCard({ selectedVehicleId = "" }) {
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  const [vehicleId, setVehicleId] = useState(selectedVehicleId || "");
  const [data, setData] = useState({ total: 0, items: [], skip: 0, limit: 20 });

  useEffect(() => {
    setVehicleId(selectedVehicleId || "");
  }, [selectedVehicleId]);

  async function load({ nextSkip = 0 } = {}) {
    setLoading(true);
    setErr("");
    try {
      const json = await fetchTrips({ vehicleId, limit: data.limit, skip: nextSkip });
      setData(json);
    } catch (e) {
      setErr(e?.message || "Failed to load trips");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load({ nextSkip: 0 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vehicleId]);

  const canPrev = data.skip > 0;
  const canNext = data.skip + data.limit < data.total;

  return (
    <div className="card">
      <div className="cardHeader">
        <div>
          <div className="cardTitle">Trip History</div>
          <div className="muted">Past trips completed by vehicles</div>
        </div>

        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input
            value={vehicleId}
            onChange={(e) => setVehicleId(e.target.value)}
            placeholder="Filter by vehicleId (e.g. V1)"
            className="input"
            style={{ width: 220 }}
          />
          <button className="btn" onClick={() => load({ nextSkip: 0 })} disabled={loading}>
            Refresh
          </button>
        </div>
      </div>

      {err ? <div className="error">{err}</div> : null}
      {loading ? <div className="muted">Loading…</div> : null}

      <div style={{ display: "grid", gap: 10, marginTop: 10 }}>
        {data.items.map((t) => (
          <div key={t._id} className="rowCard">
            <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
              <div>
                <div style={{ fontWeight: 700 }}>
                  Vehicle: {t.vehicleId} <span className="muted">({t.mode || "unknown"})</span>
                </div>
                <div className="muted">
                  {fmt(t.startTime)} → {fmt(t.endTime)}
                </div>
              </div>
              <div className="muted" style={{ textAlign: "right" }}>
                Points: {t?.stats?.points ?? (t?.path?.length ?? 0)}
                <br />
                Avg speed: {t?.stats?.avg_speed_kmh ?? "—"} km/h
              </div>
            </div>
            <div className="muted" style={{ marginTop: 8 }}>
              Start: {t?.start?.lat?.toFixed?.(5)}, {t?.start?.lon?.toFixed?.(5)}{" "}
              • End: {t?.end?.lat?.toFixed?.(5)}, {t?.end?.lon?.toFixed?.(5)}
            </div>
          </div>
        ))}

        {!loading && data.items.length === 0 ? (
          <div className="muted">No trips found yet. Let a vehicle finish a route to generate history.</div>
        ) : null}
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 12 }}>
        <button
          className="btn"
          disabled={!canPrev || loading}
          onClick={() => load({ nextSkip: Math.max(0, data.skip - data.limit) })}
        >
          Prev
        </button>
        <div className="muted">
          Showing {data.items.length} of {data.total}
        </div>
        <button
          className="btn"
          disabled={!canNext || loading}
          onClick={() => load({ nextSkip: data.skip + data.limit })}
        >
          Next
        </button>
      </div>
    </div>
  );
}
