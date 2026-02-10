import React, { useMemo } from "react";

export default function DashboardTopBar({ greeting, location, temperature, selectedMode }) {
  const time = useMemo(() => {
    const d = new Date();
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }, []);

  const date = useMemo(() => {
    const d = new Date();
    return d.toLocaleDateString([], { weekday: "short", day: "2-digit", month: "short" });
  }, []);

  return (
    <div className="topbar glass">
      <div className="topbar__pill">
        <div className="topbar__time">{time}</div>
        <span className="dotSmall" />
        <div className="muted">{date}</div>
      </div>

      <div className="topbar__center">
        <div>
          <div className="topbar__greeting">{greeting}</div>
          <div className="muted">
            📍 {location} <span className="dotSmall" /> {temperature} <span className="dotSmall" /> {selectedMode}
          </div>
        </div>
      </div>

      <div className="topbar__pill">
        <div className="avatar" />
        <div style={{ fontWeight: 900 }}>Live</div>
      </div>
    </div>
  );
}
