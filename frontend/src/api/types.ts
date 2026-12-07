// Owner: M2 (Data & Console). Shapes copied from docs/01-design/API.md: if the API changes, change them here only.
export type Category = "Network" | "Billing" | "Recharge" | "Activation" | "Other";
export type Urgency = "low" | "medium" | "high";

export interface CaseSummary {
  id: string;
  received_at: string;
  snippet: string;
  category: Category;
  urgency: Urgency;
  needs_human: boolean;
  status: "triaged" | "needs_human" | "decided";
  incident_id: string | null;
}

export interface NewComplaint {
  text: string;
  channel: "app" | "web" | "email" | "chat" | "call_note";
  service: string;
  location?: string;
  customer_ref?: string;
}

export interface LoginResult {
  access_token: string;
  role: "agent" | "supervisor";
}

export interface ApiErrorBody {
  error: { code: string; message: string; details: { field?: string; issue: string }[] };
}

export interface TraceAttempt {
  provider: string; system_prompt: string; user_prompt: string; output: string | null; error: string | null;
  latency_ms: number; guardrail_passed: boolean | null; violations: { rule: string; match: string }[];
}
export interface AuditEvent { event_type: string; actor: string; payload: Record<string, unknown>; created_at: string }

export interface CaseView {
  id: string; status: "triaged" | "needs_human" | "decided"; version: number; received_at: string; text_masked: string;
  service: string; location: string | null; customer_ref: string | null; missing_fields: string[];
  classification: { category: Category; confidence: number; margin: number; scores: Record<string, number>; top_terms: string[];
    intent: string; urgency: Urgency; urgency_reasons: string[] };
  links: { complaint_id: string; link_type: string; similarity: number; reason: string }[];
  incident: { id: string; status: string; complaint_count: number } | null;
  evidence: { id: string; type: string; title: string; score: number; snippet: string }[];
  needs_human: boolean; fallback_reasons: string[];
  suggested_action: { code: string; text: string; evidence_ids: string[] };
  draft: { text: string; provider: string; guardrail_passed: boolean; violations: { rule: string; match: string }[] };
  processing_ms: number; llm_trace: TraceAttempt[];
  decision: { action: string; edited: boolean; edit_distance: number; triage_seconds: number; final_text: string | null; decided_at: string } | null;
}

export type DecisionAction = "approve" | "edit_approve" | "escalate" | "request_clarification" | "reject_draft";
export interface DecisionResult { decision_id: string; action: DecisionAction; edited: boolean; edit_distance: number; triage_seconds: number; guardrail_warnings: string[] }

export interface OperationalMetrics {
  cases: number; decided: number; median_triage_seconds: number | null; manual_baseline_median_seconds: number;
  acceptance: { approved_unchanged: number; edited: number; rejected: number };
  fallback_rate: number; by_category: Record<string, number>;
}
