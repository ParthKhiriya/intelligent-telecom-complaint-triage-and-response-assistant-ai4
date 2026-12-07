// Owner: M2 (Data & Console). Small shared pieces so every page looks the same.
import type { ReactNode } from "react";

const TONES: Record<string, string> = {
  high: "bg-red-100 text-red-700 ring-red-200", medium: "bg-amber-100 text-amber-700 ring-amber-200",
  low: "bg-emerald-100 text-emerald-700 ring-emerald-200", info: "bg-indigo-100 text-indigo-700 ring-indigo-200",
  warn: "bg-orange-100 text-orange-700 ring-orange-200", ok: "bg-emerald-100 text-emerald-700 ring-emerald-200",
  bad: "bg-red-100 text-red-700 ring-red-200", grey: "bg-slate-100 text-slate-600 ring-slate-200",
};

export function Chip({ tone = "grey", children }: { tone?: string; children: ReactNode }) {
  return <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${TONES[tone] ?? TONES.grey}`}>{children}</span>;
}

export const urgencyTone = (u: string) => (u === "high" ? "high" : u === "medium" ? "medium" : "low");

/** Shows a value, or "NA" when there is nothing to show (the panel asked for every field to be visible). */
export function Val({ v }: { v: ReactNode | null | undefined }) {
  const empty = v === null || v === undefined || v === "" || (Array.isArray(v) && v.length === 0);
  return empty ? <span className="text-slate-400">NA</span> : <>{v}</>;
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <div><div className="label">{label}</div><div className="mt-0.5 text-sm font-medium text-slate-800"><Val v={children} /></div></div>;
}

export function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="card p-5">
      <div className="mb-3 flex items-baseline gap-2"><h2 className="text-base font-semibold">{title}</h2>{hint && <span className="text-xs text-slate-500">{hint}</span>}</div>
      {children}
    </section>
  );
}

export function Bar({ value, tone = "bg-indigo-500" }: { value: number; tone?: string }) {
  return <div className="h-2 w-full rounded-full bg-slate-100"><div className={`h-2 rounded-full ${tone}`} style={{ width: `${Math.round(Math.max(0, Math.min(1, value)) * 100)}%` }} /></div>;
}

export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) {
  return <div className="card p-4"><div className="label">{label}</div><div className="mt-1 text-2xl font-bold">{value}</div>{sub && <div className="text-xs text-slate-500">{sub}</div>}</div>;
}
