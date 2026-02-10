import React from "react";

export default function VehicleListCard({
  vehicles = [],
  selectedId,
  onSelect,
  onManualTick,
  transportMode,
}) {
  return (
    <div className="card glass card--left">
      <div className="card__head">
        <div>
          <div className="card__title">Vehicles</div>
          <div className="muted">Live tracking <span className="dot" /> mode: {transportMode}</div>
        </div>
        <button className="btn btn--small" onClick={onManualTick}>
          Manual Tick
        </button>
      </div>

      <div className="list">
        {vehicles.length === 0 && <div className="muted">No vehicles yet (waiting for socket updates).</div>}

        {vehicles.map((v) => {
          const isActive = v.id === selectedId;
          return (
            <button
              key={v.id}
              className={`listItem ${isActive ? "listItem--active" : ""}`}
              onClick={() => onSelect(v.id)}
            >
              <div className="listItem__top">
                <div className="listItem__name">
                  {v.label || v.name || v.id}
                  {isActive && <span className="pill">Selected</span>}
                </div>
                <span className="badge badge--ok">LIVE</span>
              </div>

              <div className="listItem__meta muted">
                <span>ID: {v.id}</span>
                <span className="dotSmall" />
                <span>type: {v.type || transportMode}</span>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
