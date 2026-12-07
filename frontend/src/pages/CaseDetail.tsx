// Owner: M2 (Data & Console)
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ApiError, decide, getCase } from "../api/client";
import type { CaseView, DecisionAction } from "../api/types";
import { UrgencyBadge } from "../components/Badge";

export default function CaseDetail() {
  const { id = "" } = useParams();
  const [c, setC] = useState<CaseView | null>(null);
  const [text, setText] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => getCase(id).then((v) => { setC(v); setText(v.draft.text); }).catch(() => setError("Could not load this case."));
  useEffect(() => { void load(); }, [id]);

  async function submit(action: DecisionAction) {
    if (!c) return;
    setMessage(null); setError(null);
    const edited = text !== c.draft.text;
    const body = { action: action === "approve" && edited ? ("edit_approve" as const) : action,
                   final_text: action === "approve" || action === "edit_approve" ? text : undefined, expected_version: c.version };
    try {
      const r = await decide(id, body);
      setMessage(`Saved (${r.action}, edit distance ${r.edit_distance}, ${r.triage_seconds}s)` + (r.guardrail_warnings.length ? `. Guardrail warnings: ${r.guardrail_warnings.join(", ")}` : ""));
      await load();
    } catch (e) {
      // 409 = someone else decided this case first (optimistic lock); reload so the agent sees the current state
      if (e instanceof ApiError && e.status === 409) { setError("Someone else already decided this case. Reloaded."); await load(); }
      else setError(e instanceof Error ? e.message : "Failed.");
    }
  }

  if (!c) return error ? <p role="alert" className="text-red-700">{error}</p> : <p>Loading...</p>;
  const decided = c.status === "decided";
  return (
    <div className="space-y-4">
      <div className="rounded bg-white p-4 shadow">
        <div className="mb-2 flex items-center gap-3">
          <UrgencyBadge urgency={c.classification.urgency} />
          <b>{c.classification.category}</b>
          <span className="text-sm text-slate-500">confidence {Math.round(c.classification.confidence * 100)}% | {c.classification.intent}</span>
          <span className="ml-auto text-sm">{c.status}</span>
        </div>
        <p>{c.text_masked}</p>
        {c.needs_human && <p className="mt-2 rounded bg-amber-50 p-2 text-sm">Needs a human: {c.fallback_reasons.join(", ")}</p>}
        {c.incident && <p className="mt-2 text-sm">Part of incident {c.incident.id} ({c.incident.complaint_count} complaints, {c.incident.status})</p>}
        {c.links.map((l) => <p key={l.complaint_id} className="text-sm text-slate-600">{l.link_type}: {l.reason} ({l.similarity.toFixed(2)})</p>)}
      </div>
      <div className="rounded bg-white p-4 shadow">
        <h2 className="font-semibold">Suggested action: {c.suggested_action.code}</h2>
        <p className="text-sm">{c.suggested_action.text}</p>
        <h3 className="mt-3 text-sm font-semibold">Evidence</h3>
        <ul className="list-disc pl-5 text-sm">{c.evidence.map((e) => <li key={e.id}><b>{e.id}</b> {e.title} ({e.score.toFixed(2)})</li>)}
          {c.evidence.length === 0 && <li>None found. A human should answer.</li>}</ul>
      </div>
      <div className="rounded bg-white p-4 shadow">
        <h2 className="font-semibold">Draft reply <span className="text-xs font-normal text-slate-500">({c.draft.provider}, guardrail {c.draft.guardrail_passed ? "passed" : "FAILED"})</span></h2>
        <textarea className="mt-2 w-full rounded border p-2" rows={8} value={text} disabled={decided} onChange={(e) => setText(e.target.value)} />
        <div className="mt-2 flex flex-wrap gap-2">
          {(["approve", "escalate", "request_clarification", "reject_draft"] as DecisionAction[]).map((a) => (
            <button key={a} disabled={decided} onClick={() => submit(a)} className="rounded bg-slate-800 px-3 py-1 text-sm text-white disabled:opacity-40">
              {a === "approve" && text !== c.draft.text ? "approve (edited)" : a.replace("_", " ")}</button>))}
        </div>
        {message && <p role="status" className="mt-2 text-sm text-emerald-700">{message}</p>}
        {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
      </div>
    </div>
  );
}
