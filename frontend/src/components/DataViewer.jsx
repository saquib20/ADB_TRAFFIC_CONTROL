import React, { useEffect, useMemo, useState } from "react";

function parseCSV(text) {
  const lines = text.replace(/\r/g, "").split("\n").filter(Boolean);
  if (!lines.length) return { headers: [], rows: [] };

  const split = (line) => {
    const out = [];
    let cur = "";
    let inQuotes = false;

    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (ch === '"') {
        if (inQuotes && line[i + 1] === '"') {
          cur += '"';
          i++;
        } else inQuotes = !inQuotes;
      } else if (ch === "," && !inQuotes) {
        out.push(cur);
        cur = "";
      } else cur += ch;
    }
    out.push(cur);
    return out.map((s) => s.trim());
  };

  const headers = split(lines[0]);
  const rows = lines.slice(1).map(split).map((cols) => {
    const obj = {};
    headers.forEach((h, idx) => (obj[h || `col_${idx}`] = cols[idx] ?? ""));
    return obj;
  });

  return { headers, rows };
}

export default function DataViewer({ title = "CSV Viewer", csvPath, limit = 15 }) {
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  const [raw, setRaw] = useState("");

  useEffect(() => {
    if (!csvPath) return;
    let alive = true;
    setLoading(true);
    setErr("");

    fetch(csvPath)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status} for ${csvPath}`);
        return r.text();
      })
      .then((t) => {
        console.log("CSV loaded:", csvPath, "chars:", t.length);
  if (alive) setRaw(t);
      })
      .catch((e) => alive && setErr(e.message || String(e)))
      .finally(() => alive && setLoading(false));

    return () => {
      alive = false;
    };
  }, [csvPath]);

  const { headers, rows } = useMemo(() => (raw ? parseCSV(raw) : { headers: [], rows: [] }), [raw]);
  const shown = rows.slice(0, limit);

  return (
    <div className="card glass">
      <div className="card__head">
        <div>
          <div className="card__title">{title}</div>
          <div className="muted">{csvPath}</div>
        </div>
        <span className="badge badge--muted">{loading ? "Loading" : `${rows.length} rows`}</span>
      </div>

      {err && (
        <div className="muted" style={{ color: "#ff8aa0" }}>
          Error: {err}
        </div>
      )}

      {!err && headers.length > 0 && (
        <div className="tableWrap" style={{ marginTop: 10 }}>
          <table className="darkTable">
            <thead>
              <tr>
                {headers.map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.map((r, i) => (
                <tr key={i}>
                  {headers.map((h) => (
                    <td key={h}>{String(r[h] ?? "")}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {!err && !loading && headers.length === 0 && <div className="muted">No data.</div>}
    </div>
  );
}
