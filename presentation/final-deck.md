# TriageAssist: final presentation (text version of final-deck.html)

## 1. Title
**TriageAssist**, a telecom complaint triage and response assistant (problem P2). It does the boring thinking, shows its reasons, and leaves every decision to a human.

## 2. Problem
Manual triage is slow, inconsistent and blind to patterns (ten people reporting one dead tower look like ten tickets). The brief: classify, find duplicates and incidents, suggest an evidence-backed next step, draft a safe reply, evaluate honestly. Scope boundary: no automated refunds, account changes or customer-facing sending.

## 3. What we built
Done: PII masking before any model; category, confidence and explanation; rule-based urgency (escalation language, clusters); exact and semantic duplicates and suspected incidents; evidence from approved knowledge; suggested action with citations or an honest "human needed"; Gemini/OpenRouter draft behind a guardrail with template fallback; agent decisions with optimistic locking (409); JWT login with two roles; audit trail, metrics and evaluation pages.
Designed, not built: `GET /incidents`, `GET /knowledge/search`, name/address masking, real outage feed, multilingual models, queue and service split.

## 4. Architecture as built
Client (React) -> API layer (routes, JWT and roles, Pydantic validation, one error shape) -> services (TriageService, CaseService, MetricsService) -> pipeline (mask, classify, link, evidence, policy, action, draft + guardrail) -> swap points (embedder: MiniLM or TF-IDF; LLM: Gemini, OpenRouter or template; storage: PostgreSQL or memory).
Plan vs built: same modular monolith, Postgres, rule table, provider abstraction. Changed: duplicate thresholds 0.85/0.70 to 0.70/0.45 (measured MiniLM scores). Added: LLM trace, escalation urgency rule, transaction-id masking, GEMINI_MODEL. Cut: two read-only endpoints.

## 5. Key flow
Agent POST /complaints -> validate -> mask -> classify and embed -> recent complaints -> links, incident, urgency -> evidence -> policy and action -> LLM prompt -> guardrail (fail or LLM down: template) -> one DB transaction (case, links, draft, audit, LLM trace) -> 201 with the full case.

## 6. Data model
Ten tables: complaints (masked text only, version for the lock), triage_results (machine opinion, re-runnable), complaint_links, incidents, knowledge_items, case_evidence, drafts (incl. rejected unsafe draft), decisions, audit_events (append-only JSONB, holds the LLM trace), agents.

## 7. Tech stack and why
FastAPI + Pydantic (validation, we know it); TF-IDF + logistic regression (small data, explainable, calibrated probabilities); MiniLM with in-memory cosine (16 knowledge items, a vector DB would be theatre); Gemini/OpenRouter + template (drafting only, safe failure); PostgreSQL raw SQL (transactions, JSONB); JWT + bcrypt (stateless, no revocation); React + Vite + Tailwind.

## 8. Feedback loop
Live test: Gemini 404 hidden by the fallback (model id now configurable, trace shows who answered); TXN id reached the LLM (new masking rule); no incident was ever created (thresholds retuned). Evaluation: urgency recall 10% (rubric mismatch plus missing legal/harassment rule, fixed and stated openly); held-out 1.00 was too good (hard set 0.878); threshold sweep justifies 0.60. Design-review panel feedback: none recorded in the repo.

## 9. Evaluation
Hard-set accuracy 0.878 (keyword baseline 0.780); 0 silent errors (all 5 wrong cases sent to a human); duplicate precision, recall and MRR 1.00 with 0 false links on same-keyword negatives; urgency accuracy 0.927; 100% of actionable suggestions cite approved knowledge; 100% of 81 final drafts pass the guardrail, 8/8 injection replies caught, 0 violations in 12 live Gemini calls; median triage 185 ms vs 120 s manual. Limits: synthetic data, small test sets, 85% of hard cases go to a human.

## 10. Safety and transparency
Before the model: masking, complaint fenced as data in the user message, approved evidence only. After: no refund promise, time commitment, invented outage, account-change claim, unsupported number, phone or email; failure keeps the unsafe text for audit and uses the template. Every attempt (prompts, raw output, latency, verdict) is stored, shown in the UI and logged.

## 11. Code quality
320 automated tests, 11 ADRs, about 3.9k lines of app code and 2.3k of tests, 11 small commits. routes -> services -> repositories, Protocol ports and one container, every tunable value a named setting. One error shape, graceful degradation, optimistic lock. Memory and Postgres pass the same tests. No secrets in git. Tags demo-ready and demo-final.

## 12. Demo flow
Normal recharge; ambiguous (human needed); duplicate; three-complaint outage (suspected incident); prompt injection; edge case: two tabs, second approve gets 409.

## 13. Challenges
Four people in parallel (contracts first, per-member tests); thresholds that did not fire (measured and retuned); too-good synthetic accuracy (hard set, baseline, sweep); LLM failures hiding behind the fallback (trace); prompt injection (fencing, guardrail, adversarial suite); secrets (placeholders, ignored .env).

## 14. Future scope
Scale: stateless API, queue and workers, pgvector or Qdrant, caching, read replicas. Microservices: triage, cases and knowledge already have seams. Quality: real labelled data, NER masking, multilingual models, confirmed incidents from a network feed, token revocation and rate limiting.

## 15. Questions?
