// Owner: M2 (Data & Console). One place that talks to the backend. Pages never call fetch() directly.
import { MOCK_CASES } from "./mock";
import type { ApiErrorBody, AuditEvent, CaseSummary, CaseView, DecisionAction, DecisionResult, LoginResult, NewComplaint, OperationalMetrics } from "./types";

const USE_MOCK = import.meta.env.VITE_USE_MOCK !== "false";
const BASE = "/api/v1";
const TOKEN_KEY = "triage_token";

export class ApiError extends Error {
  constructor(public status: number, public body: ApiErrorBody["error"]) {
    super(body.message);
  }
}

export const getToken = () => localStorage.getItem(TOKEN_KEY);
const ROLE_KEY = "triage_role";
export const getRole = () => localStorage.getItem(ROLE_KEY);
export const setRole = (r: string | null) => (r ? localStorage.setItem(ROLE_KEY, r) : localStorage.removeItem(ROLE_KEY));
export const setToken = (t: string | null) => (t ? localStorage.setItem(TOKEN_KEY, t) : (localStorage.removeItem(TOKEN_KEY), localStorage.removeItem(ROLE_KEY)));

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const res = await fetch(BASE + path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers },
  });
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as ApiErrorBody | null;
    throw new ApiError(res.status, body?.error ?? { code: "UNKNOWN", message: res.statusText, details: [] });
  }
  return res.json() as Promise<T>;
}

export async function login(email: string, password: string): Promise<LoginResult> {
  if (USE_MOCK) return { access_token: "mock-token", role: "agent" };
  return request<LoginResult>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
}

export async function listCases(): Promise<CaseSummary[]> {
  if (USE_MOCK) return MOCK_CASES;
  const page = await request<{ items: CaseSummary[] }>("/complaints");
  return page.items;
}

export async function createComplaint(data: NewComplaint): Promise<{ id: string }> {
  if (USE_MOCK) return { id: "c-new" };
  return request<{ id: string }>("/complaints", { method: "POST", body: JSON.stringify(data) });
}

export async function getCase(id: string): Promise<CaseView> {
  return request<CaseView>(`/complaints/${id}`);
}

export async function decide(id: string, body: { action: DecisionAction; final_text?: string; expected_version: number }): Promise<DecisionResult> {
  return request<DecisionResult>(`/complaints/${id}/decision`, { method: "POST", body: JSON.stringify(body) });
}

export async function getMetrics(): Promise<OperationalMetrics> {
  return request<OperationalMetrics>("/metrics/operational");
}

export async function getAudit(id: string): Promise<{ events: AuditEvent[] }> {
  return request<{ events: AuditEvent[] }>(`/complaints/${id}/audit`);
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export async function getEvaluation(): Promise<any> {
  return request("/metrics/evaluation");
}
