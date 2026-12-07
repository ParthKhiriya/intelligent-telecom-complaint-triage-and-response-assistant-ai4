// Owner: M2 (Data & Console)
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listCases } from "../api/client";
import type { CaseSummary } from "../api/types";
import { UrgencyBadge } from "../components/Badge";

export default function Inbox() {
  const [cases, setCases] = useState<CaseSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listCases().then(setCases).catch(() => setError("Could not load the inbox."));
  }, []);

  if (error) return <p role="alert" className="text-red-700">{error}</p>;
  if (!cases) return <p>Loading...</p>;
  if (cases.length === 0) return <p>No complaints yet. <Link className="underline" to="/new">Add one</Link>.</p>;

  return (
    <table className="w-full rounded bg-white text-left text-sm shadow">
      <thead className="border-b text-slate-500">
        <tr><th className="p-2">Urgency</th><th>Category</th><th>Complaint</th><th>Needs human</th><th>Incident</th><th>Status</th></tr>
      </thead>
      <tbody>
        {cases.map((c) => (
          <tr key={c.id} className="border-b last:border-0">
            <td className="p-2"><UrgencyBadge urgency={c.urgency} /></td>
            <td>{c.category}</td>
            <td className="max-w-md truncate"><Link className="underline" to={`/cases/${c.id}`}>{c.snippet}</Link></td>
            <td>{c.needs_human ? "Yes" : "No"}</td>
            <td>{c.incident_id ? "Yes" : ""}</td>
            <td>{c.status}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
