// Owner: M2 (Data & Console)
const COLORS: Record<string, string> = {
  high: "bg-red-100 text-red-800", medium: "bg-amber-100 text-amber-800", low: "bg-emerald-100 text-emerald-800",
};

export function UrgencyBadge({ urgency }: { urgency: string }) {
  return <span className={`rounded px-2 py-0.5 text-xs font-medium ${COLORS[urgency] ?? "bg-slate-100"}`}>{urgency}</span>;
}
