// Owner: M2 (Data & Console)
import { useEffect, useState } from "react";
import { getMetrics } from "../api/client";
import type { OperationalMetrics } from "../api/types";

const pct = (x: number) => `${Math.round(x * 100)}%`;

export default function Metrics() {
  const [m, setM] = useState<OperationalMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { getMetrics().then(setM).catch(() => setError("Metrics are for supervisors only (or the API is down).")); }, []);
  if (error) return <p role="alert" className="text-red-700">{error}</p>;
  if (!m) return <p>Loading...</p>;
  const tiles: [string, string][] = [
    ["Cases", String(m.cases)], ["Decided", String(m.decided)],
    ["Median triage", m.median_triage_seconds === null ? "n/a" : `${m.median_triage_seconds}s (manual ${m.manual_baseline_median_seconds}s)`],
    ["Approved unchanged", pct(m.acceptance.approved_unchanged)], ["Edited", pct(m.acceptance.edited)],
    ["Rejected", pct(m.acceptance.rejected)], ["Sent to human", pct(m.fallback_rate)],
  ];
  return (
    <div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {tiles.map(([k, v]) => <div key={k} className="rounded bg-white p-3 shadow"><div className="text-xs text-slate-500">{k}</div><div className="text-lg font-semibold">{v}</div></div>)}
      </div>
      <h2 className="mt-4 font-semibold">By category</h2>
      <ul className="list-disc pl-5 text-sm">{Object.entries(m.by_category).map(([k, v]) => <li key={k}>{k}: {v}</li>)}</ul>
    </div>
  );
}
