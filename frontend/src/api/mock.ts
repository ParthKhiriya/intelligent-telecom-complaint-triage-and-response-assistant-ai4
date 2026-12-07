// Owner: M2 (Data & Console). Sample data so every page renders before the backend exists (Step 1e).
import type { CaseSummary } from "./types";

export const MOCK_CASES: CaseSummary[] = [
  { id: "c-001", received_at: "2026-12-07T08:12:00+05:30", snippet: "No internet since 8 am in Sardarpura, Jodhpur. [PHONE]...",
    category: "Network", urgency: "high", needs_human: false, status: "triaged", incident_id: "INC-7" },
  { id: "c-002", received_at: "2026-12-07T08:20:00+05:30", snippet: "Recharged 299 via UPI but plan not active. Txn ref [TXN_REF]",
    category: "Recharge", urgency: "medium", needs_human: false, status: "triaged", incident_id: null },
  { id: "c-003", received_at: "2026-12-07T08:31:00+05:30", snippet: "Nothing works and I am very frustrated",
    category: "Network", urgency: "high", needs_human: true, status: "needs_human", incident_id: null },
];
