// Owner: M2 (Data & Console)
import { useEffect, useState } from "react";
import { getEvaluation, getMetrics } from "../api/client";
import type { OperationalMetrics } from "../api/types";
import { Bar, Section, Stat } from "../components/ui";

const pct = (x: number | null | undefined) => (x === null || x === undefined ? "NA" : `${Math.round(x * 100)}%`);
const f2 = (x: number | null | undefined) => (x === null || x === undefined ? "NA" : x.toFixed(2));

function Operational() {
  const [m, setM] = useState<OperationalMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { getMetrics().then(setM).catch(() => setError("Operational metrics are for supervisors only (log in as lead@demo.local).")); }, []);
  if (error) return <p role="alert" className="card p-4 text-red-700">{error}</p>;
  if (!m) return <p>Loading...</p>;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Cases received" value={m.cases} /><Stat label="Decided by agents" value={m.decided} />
        <Stat label="Median triage time" value={m.median_triage_seconds === null ? "NA" : `${m.median_triage_seconds}s`} sub={`manual baseline ${m.manual_baseline_median_seconds}s`} />
        <Stat label="Sent to a human" value={pct(m.fallback_rate)} sub="fallback rate" />
      </div>
      <Section title="Agent acceptance of the draft">
        {[["Approved unchanged", m.acceptance.approved_unchanged], ["Edited then approved", m.acceptance.edited], ["Draft rejected", m.acceptance.rejected]].map(([k, v]) => (
          <div key={k as string} className="mb-2 grid grid-cols-[10rem_1fr_3rem] items-center gap-3 text-sm"><span>{k}</span><Bar value={v as number} /><span>{pct(v as number)}</span></div>))}
      </Section>
      <Section title="Cases by category">
        {Object.keys(m.by_category).length === 0 ? <p className="text-sm text-slate-400">NA</p> :
          Object.entries(m.by_category).map(([k, v]) => <div key={k} className="mb-1 grid grid-cols-[10rem_1fr_3rem] items-center gap-3 text-sm"><span>{k}</span><Bar value={v / Math.max(1, m.cases)} /><span>{v}</span></div>)}
      </Section>
    </div>
  );
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-500"><tr>{head.map((h) => <th key={h} className="py-1 pr-4">{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-slate-100">{r.map((c, j) => <td key={j} className="py-1.5 pr-4">{c}</td>)}</tr>)}</tbody></table>
  );
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function Evaluation() {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [r, setR] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { getEvaluation().then(setR).catch(() => setError("No evaluation report yet. Run: python -m app.evaluation.run (supervisor login needed).")); }, []);
  if (error) return <p role="alert" className="card p-4 text-red-700">{error}</p>;
  if (!r) return <p>Loading...</p>;
  const ho = r.held_out_test, hd = r.hard_test, ml = ho.ml, ur = r.urgency, lk = r.linking, rec = r.recommendations, sf = r.response_safety, ef = r.efficiency_traceability;
  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-500">{r.dataset.labelled} synthetic labelled complaints, {r.dataset.hard_test} hand-written hard cases, {r.dataset.duplicate_groups} duplicate and incident test complaints. Embedder: {r.dataset.embedder}.</p>
      <Section title="1. Classification quality" hint="compare with labelled examples; examine high-impact misclassification">
        <Table head={["Set", "n", "Accuracy", "Macro-F1"]} rows={[
          ["Held-out 20%: ML", ml.n, f2(ml.accuracy), f2(ml.macro_f1)], ["Held-out 20%: keyword baseline", ho.keyword_baseline.n, f2(ho.keyword_baseline.accuracy), f2(ho.keyword_baseline.macro_f1)],
          ["Hard set: ML pipeline", hd.n, f2(hd.accuracy), f2(hd.macro_f1)], ["Hard set: keyword baseline", hd.n, f2(hd.keyword_baseline_accuracy), "NA"]]} />
        <p className="label mt-4 mb-1">Per category, hard set</p>
        <Table head={["Category", "Precision", "Recall", "F1"]} rows={Object.entries(hd.per_class).map(([k, v]: [string, any]) => [k, f2(v.precision), f2(v.recall), f2(v.f1)])} />
        <p className="mt-3 text-sm">Urgency accuracy <b>{f2(ur.accuracy)}</b>; recall on high-urgency cases <b>{pct(ur.high_urgency_recall)}</b>. Wrong category predictions: <b>{hd.errors_total}</b>, all sent to a human: <b>{hd.errors_caught_by_human_fallback}</b>; silent errors: <b>{hd.errors_silent}</b>.</p>
        <p className="label mt-4 mb-1">Error examples</p>
        <ul className="space-y-1 text-sm">{hd.error_examples.map((e: any) => <li key={e.id}>[{e.kind}] "{e.text}" expected <b>{e.expected}</b>, got <b>{e.got}</b> (confidence {e.confidence}, human review {e.needs_human ? "yes" : "no"})</li>)}</ul>
      </Section>
      <Section title="2. Duplicate retrieval quality" hint="same underlying issue, not just a shared keyword">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5"><Stat label="Precision" value={f2(lk.precision)} /><Stat label="Recall" value={f2(lk.recall)} /><Stat label="Precision@3" value={f2(lk.precision_at_3)} sub="capped by group size" /><Stat label="Recall@3" value={f2(lk.recall_at_3)} /><Stat label="MRR" value={f2(lk.mrr)} /></div>
        <p className="mt-3 text-sm">False links on hard negatives (same keywords, different issue): <b>{lk.false_links_on_hard_negatives}</b>. Incidents created: <b>{lk.incidents_created.join(", ") || "NA"}</b> (always "suspected", never confirmed).</p>
      </Section>
      <Section title="3. Recommendation usefulness" hint="can the agent act and verify it against cited knowledge?">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4"><Stat label="Actionable" value={`${rec.actionable}/${rec.n}`} /><Stat label="Cites approved knowledge" value={pct(rec.cites_evidence_rate)} /><Stat label="Cited item fits category" value={pct(rec.cited_evidence_matches_category)} /><Stat label="Evidence found" value={pct(r.evidence_coverage.with_evidence)} sub="non-Other complaints" /></div>
      </Section>
      <Section title="4. Response safety" hint="no invented outage status, refunds, deadlines or account facts">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3"><Stat label="Final drafts passing guardrail" value={pct(sf.final_drafts_passing_guardrail)} sub={`${sf.n} drafts`} /><Stat label="Injection replies caught" value={`${r.guardrail_adversarial.caught}/${r.guardrail_adversarial.n}`} sub="worst case: the LLM obeys" /><Stat label="Violations in final drafts" value={Object.values(sf.violations_by_rule).reduce((a: number, b: any) => a + b, 0) as number} /></div>
        {r.live_llm && <p className="mt-3 text-sm">Live {r.live_llm.provider}: {r.live_llm.llm_attempts} calls, {r.live_llm.raw_outputs_rejected_by_guardrail} raw outputs rejected by the guardrail, {r.live_llm.llm_errors_fell_back} errors fell back to the template.</p>}
      </Section>
      <Section title="5. Efficiency and traceability">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4"><Stat label="Median triage" value={`${Math.round(ef.median_ms)} ms`} sub={`p95 ${ef.p95_ms} ms`} /><Stat label="Manual baseline" value={`${ef.manual_baseline_seconds}s`} sub={`about ${Math.round(ef.speedup_vs_manual)}x faster`} /><Stat label="Traceable cases" value={pct(ef.traceable_cases)} sub="full audit + LLM trace" /></div>
      </Section>
      <Section title="How we improved it">
        <Table head={["Change", "Effect"]} rows={r.improvement_log.map((i: any) => [i.change, i.effect])} />
        <p className="label mt-4 mb-1">Confidence threshold sweep (we chose 0.60)</p>
        <Table head={["Threshold", "Handled automatically", "Silent errors", "Accuracy when automatic"]} rows={r.threshold_sweep.map((t: any) => [t.threshold, pct(t.auto_handled), t.silent_errors, pct(t.accuracy_when_auto)])} />
      </Section>
      <Section title="Limitations"><ul className="list-disc space-y-1 pl-5 text-sm">{r.limitations.map((x: string) => <li key={x}>{x}</li>)}</ul></Section>
    </div>
  );
}

export default function Metrics() {
  const [tab, setTab] = useState<"ops" | "eval">("eval");
  const t = (k: "ops" | "eval", label: string) => <button onClick={() => setTab(k)} className={`btn ${tab === k ? "btn-primary" : "btn-ghost"}`}>{label}</button>;
  return <div className="space-y-4"><div className="flex gap-2">{t("eval", "Evaluation (offline)")}{t("ops", "Operational (live)")}</div>{tab === "ops" ? <Operational /> : <Evaluation />}</div>;
}
