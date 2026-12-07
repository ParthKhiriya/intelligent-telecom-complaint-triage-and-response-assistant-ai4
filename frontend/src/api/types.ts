// Owner: M2 (Data & Console). Shapes copied from docs/01-design/API.md: if the API changes, change them here only.
export type Category = "Network" | "Billing" | "Recharge" | "Activation" | "Other";
export type Urgency = "low" | "medium" | "high";

export interface CaseSummary {
  id: string;
  received_at: string;
  text_preview: string;
  category: Category;
  urgency: Urgency;
  confidence: number;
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
