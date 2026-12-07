// Owner: M2 (Data & Console)
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listCases } from "../api/client";
import type { CaseSummary } from "../api/types";
import { Chip, Stat, urgencyTone } from "../components/ui";

export default function Inbox() {
  const [cases, setCases] = useState<CaseSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { listCases().then(setCases).catch(() => setError("Could not load the inbox.")); }, []);

  if (error) return <p role="alert" className="card p-4 text-red-700">{error}</p>;
  if (!cases) return <p>Loading...</p>;
  const count = (f: (c: CaseSummary) => boolean) => cases.filter(f).length;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Cases" value={cases.length} />
        <Stat label="High urgency" value={count((c) => c.urgency === "high")} />
        <Stat label="Needs a human" value={count((c) => c.needs_human)} />
        <Stat label="In an incident" value={count((c) => !!c.incident_id)} />
      </div>
      {cases.length === 0 ? <div className="card p-6">No complaints yet. <Link className="text-indigo-600 underline" to="/new">Add one</Link>.</div> : (
        <div className="card overflow-hidden">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr><th className="p-3">Urgency</th><th>Category</th><th>Complaint</th><th>Review</th><th>Incident</th><th>Status</th></tr>
            </thead>
            <tbody>
              {cases.map((c) => (
                <tr key={c.id} className="border-t border-slate-100 hover:bg-indigo-50/40">
                  <td className="p-3"><Chip tone={urgencyTone(c.urgency)}>{c.urgency}</Chip></td>
                  <td><Chip tone="info">{c.category}</Chip></td>
                  <td className="max-w-md truncate"><Link className="font-medium text-slate-800 hover:text-indigo-600" to={`/cases/${c.id}`}>{c.snippet}</Link></td>
                  <td>{c.needs_human ? <Chip tone="warn">human needed</Chip> : <Chip tone="ok">draft ready</Chip>}</td>
                  <td>{c.incident_id ? <Chip tone="bad">suspected</Chip> : <span className="text-slate-400">NA</span>}</td>
                  <td><Chip tone={c.status === "decided" ? "ok" : "grey"}>{c.status}</Chip></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
