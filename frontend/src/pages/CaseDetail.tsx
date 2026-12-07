// Owner: M2 (Data & Console)
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, decide, getAudit, getCase } from "../api/client";
import type { AuditEvent, CaseView, DecisionAction, TraceAttempt } from "../api/types";
import { Bar, Chip, Field, Section, Val, urgencyTone } from "../components/ui";

function Tile({ label, children, tone }: { label: string; children: React.ReactNode; tone?: string }) {
  return <div className={`card p-4 ${tone ?? ""}`}><div className="label">{label}</div><div className="mt-1 text-base font-semibold"><Val v={children} /></div></div>;
}

function TraceCard({ a, n }: { a: TraceAttempt; n: number }) {
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
        <b>Attempt {n}: {a.provider}</b><Chip tone="grey">{a.latency_ms} ms</Chip>
        {a.error ? <Chip tone="bad">call failed</Chip> : <Chip tone="ok">answered</Chip>}
        {a.guardrail_passed === null ? <Chip tone="grey">guardrail not run</Chip> : a.guardrail_passed ? <Chip tone="ok">guardrail passed</Chip> : <Chip tone="bad">guardrail rejected</Chip>}
      </div>
      {a.error && <p className="mb-2 rounded bg-red-50 p-2 text-xs text-red-700">{a.error}</p>}
      {a.violations.length > 0 && <p className="mb-2 text-xs text-red-700">Violations: {a.violations.map((v) => `${v.rule} ("${v.match}")`).join(", ")}</p>}
      {[["Prompt sent: system (rules the model must follow)", a.system_prompt], ["Prompt sent: user (evidence + complaint fenced in tags)", a.user_prompt], ["Raw model output", a.output]].map(([t, body]) => (
        <details key={t as string} className="mb-1" open={t === "Raw model output"}>
          <summary className="cursor-pointer text-xs font-semibold text-slate-600">{t}</summary>
          <pre className="mt-1 max-h-60 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{(body as string | null) ?? "NA"}</pre>
        </details>
      ))}
    </div>
  );
}

export default function CaseDetail() {
  const { id = "" } = useParams();
  const [c, setC] = useState<CaseView | null>(null);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [text, setText] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const v = await getCase(id);
      setC(v); setText(v.decision?.final_text ?? v.draft.text);
      setAudit((await getAudit(id)).events);
    } catch { setError("Could not load this case."); }
  };
  useEffect(() => { void load(); }, [id]);

  async function submit(action: DecisionAction) {
    if (!c) return;
    setMessage(null); setError(null);
    const needsText = action === "approve" || action === "edit_approve";
    const edited = text !== c.draft.text;
    try {
      const r = await decide(id, { action: needsText && edited ? "edit_approve" : action, final_text: needsText ? text : undefined, expected_version: c.version });
      setMessage(`Decision saved: ${r.action}. Edited: ${r.edited ? "yes" : "no"} (edit distance ${r.edit_distance}). Triage took ${r.triage_seconds}s.` + (r.guardrail_warnings.length ? ` Guardrail warnings on your text: ${r.guardrail_warnings.join(", ")}.` : ""));
      await load();
    } catch (e) {
      // 409 = someone else decided first (optimistic lock); reload so the agent sees the current state
      if (e instanceof ApiError && e.status === 409) { setError("Someone else already decided this case. Reloaded."); await load(); }
      else setError(e instanceof Error ? e.message : "Failed.");
    }
  }

  if (!c) return error ? <p role="alert" className="card p-4 text-red-700">{error}</p> : <p>Loading...</p>;
  const k = c.classification, decided = c.status === "decided";
  const scores = Object.entries(k.scores).sort((a, b) => b[1] - a[1]);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
        <Link to="/" className="text-indigo-600 hover:underline">Inbox</Link> / <span className="font-mono">{c.id.slice(0, 8)}</span>
        <Chip tone={decided ? "ok" : c.needs_human ? "warn" : "info"}>{c.status}</Chip>
        <span>received {new Date(c.received_at).toLocaleString()}</span><span>triaged in {c.processing_ms} ms</span><span>version {c.version}</span>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Tile label="Category">{k.category}</Tile>
        <Tile label="Urgency"><Chip tone={urgencyTone(k.urgency)}>{k.urgency}</Chip></Tile>
        <Tile label="Confidence">{`${Math.round(k.confidence * 100)}% ${c.fallback_reasons.includes("low_confidence") ? "(low)" : ""}`}</Tile>
        <Tile label="Related incident">{c.incident ? `possible: ${c.incident.status}, ${c.incident.complaint_count} complaints` : c.links.length ? "possible: related complaints found" : null}</Tile>
        <Tile label="Suggested action">{c.suggested_action.code}</Tile>
        <Tile label="Evidence">{c.evidence.length ? c.evidence.map((e) => e.id).join(", ") : "none available"}</Tile>
        <Tile label="Response draft">{decided ? "decided by agent" : "agent review required"}</Tile>
        <Tile label="Needs human">{c.needs_human ? `yes: ${c.fallback_reasons.join(", ")}` : "no"}</Tile>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="space-y-4">
          <Section title="Complaint" hint="personal data is masked before any model sees it">
            <p className="rounded-lg bg-slate-50 p-3 text-sm">{c.text_masked}</p>
            <div className="mt-3 grid grid-cols-3 gap-3"><Field label="Service">{c.service}</Field><Field label="Location">{c.location}</Field><Field label="Customer">{c.customer_ref}</Field></div>
            <div className="mt-3"><Field label="Missing details">{c.missing_fields.join(", ")}</Field></div>
          </Section>
          <Section title="Why this classification" hint="explainable, not a black box">
            <div className="space-y-1.5">{scores.map(([name, s]) => (
              <div key={name} className="grid grid-cols-[6rem_1fr_3rem] items-center gap-2 text-xs"><span>{name}</span><Bar value={s} tone={name === k.category ? "bg-indigo-500" : "bg-slate-300"} /><span className="text-right">{Math.round(s * 100)}%</span></div>))}</div>
            <div className="mt-3 grid grid-cols-2 gap-3"><Field label="Margin over 2nd best">{`${Math.round(k.margin * 100)} points`}</Field><Field label="Intent">{k.intent}</Field>
              <Field label="Top terms">{k.top_terms.join(", ")}</Field><Field label="Urgency reasons">{k.urgency_reasons.join(", ")}</Field></div>
          </Section>
          <Section title="Duplicates and incident">
            {c.links.length === 0 && !c.incident ? <p className="text-sm text-slate-400">NA: no related complaints found.</p> : <>
              {c.incident && <p className="mb-2 text-sm"><Chip tone="bad">{c.incident.status}</Chip> incident {c.incident.id.slice(0, 8)}: {c.incident.complaint_count} complaints. Never confirmed automatically: only a person can confirm.</p>}
              {c.links.map((l) => <p key={l.complaint_id} className="text-sm"><Chip tone="info">{l.link_type}</Chip> <Link className="font-mono text-indigo-600" to={`/cases/${l.complaint_id}`}>{l.complaint_id.slice(0, 8)}</Link> {l.reason}</p>)}</>}
          </Section>
        </div>

        <div className="space-y-4">
          <Section title="Suggested next step">
            <p className="text-sm"><Chip tone="info">{c.suggested_action.code}</Chip> {c.suggested_action.text}</p>
            <p className="label mt-3">Verify against cited knowledge</p>
            {c.evidence.length === 0 ? <p className="text-sm text-slate-400">none available: no approved source matched, so a human must decide.</p> :
              c.evidence.map((e) => <div key={e.id} className="mt-2 rounded-lg border border-slate-200 p-2 text-sm"><div className="flex items-center gap-2"><Chip tone="ok">{e.id}</Chip><b>{e.title}</b><span className="ml-auto text-xs text-slate-500">{e.type}, match {e.score.toFixed(2)}</span></div><p className="mt-1 text-xs text-slate-600">{e.snippet}</p></div>)}
          </Section>
          <Section title="Draft reply" hint="never sent automatically: the agent reviews it">
            <div className="mb-2 flex flex-wrap gap-2 text-xs"><Chip tone="grey">written by {c.draft.provider}</Chip>{c.draft.guardrail_passed ? <Chip tone="ok">guardrail passed</Chip> : <Chip tone="bad">guardrail failed</Chip>}
              {c.draft.violations.map((v) => <Chip key={v.rule + v.match} tone="bad">{v.rule}</Chip>)}</div>
            <textarea className="input" rows={8} value={text} disabled={decided} onChange={(e) => setText(e.target.value)} />
            <div className="mt-3 flex flex-wrap gap-2">
              <button className="btn btn-primary" disabled={decided} onClick={() => submit("approve")}>{text !== c.draft.text ? "Approve edited" : "Approve"}</button>
              {(["escalate", "request_clarification", "reject_draft"] as DecisionAction[]).map((a) => <button key={a} className="btn btn-ghost" disabled={decided} onClick={() => submit(a)}>{a.replace("_", " ")}</button>)}
            </div>
            {message && <p role="status" className="mt-3 rounded-lg bg-emerald-50 p-2 text-sm text-emerald-700">{message}</p>}
            {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-2 text-sm text-red-700">{error}</p>}
            {c.decision && <div className="mt-3 grid grid-cols-4 gap-2 rounded-lg bg-slate-50 p-3"><Field label="Decision">{c.decision.action}</Field><Field label="Edited">{c.decision.edited ? "yes" : "no"}</Field><Field label="Edit distance">{String(c.decision.edit_distance)}</Field><Field label="Triage time">{`${c.decision.triage_seconds}s`}</Field></div>}
          </Section>
        </div>
      </div>

      <Section title="What went into the LLM and what came back" hint="every attempt is stored and logged (backend/logs/llm_calls.jsonl)">
        {c.llm_trace.length === 0 ? <p className="text-sm text-slate-400">NA: no trace stored for this case.</p> : <div className="space-y-3">{c.llm_trace.map((a, i) => <TraceCard key={i} a={a} n={i + 1} />)}</div>}
        <p className="mt-3 text-xs text-slate-500">Guardrail rules checked on every draft: no refund or compensation promise, no time commitment, no outage claim without an approved bulletin, no claim that an account was changed, no number that is not in the complaint or the evidence, no phone or email.</p>
      </Section>

      <Section title="Audit trail" hint="append-only: who or what did what, and when">
        <ol className="space-y-1 text-sm">{audit.map((e, i) => <li key={i} className="flex gap-3"><span className="w-20 shrink-0 text-xs text-slate-400">{new Date(e.created_at).toLocaleTimeString()}</span><Chip tone="grey">{e.event_type}</Chip><span className="text-xs text-slate-500">{e.actor.slice(0, 8)}</span></li>)}</ol>
      </Section>
    </div>
  );
}
