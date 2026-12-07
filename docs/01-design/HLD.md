# High-Level Design: TriageAssist, a Telecom Complaint Triage and Response Assistant

Version 1.0 (design checkpoint, 2026-12-07). Related: [LLD](LLD.md), [API](API.md), [DATA_MODEL](DATA_MODEL.md), [DATASET_AND_EVALUATION](DATASET_AND_EVALUATION.md).

## 1. Problem summary

A telecom service desk receives many complaints about network outages, billing errors, recharge failures and service activation. Agents triage each complaint by hand. This is slow, inconsistent, creates duplicate tickets for the same outage and leads to repeat contacts.

**TriageAssist** processes every incoming complaint through an explainable pipeline:
1. Validate the input and mask personal data.
2. Classify the complaint (category, intent and urgency, each with a confidence value).
3. Link it to duplicates and related incidents.
4. Retrieve approved evidence.
5. Suggest an evidence-backed next action.
6. Draft a customer-safe reply.

A human agent reviews and approves every reply. Each step is recorded for audit and measurement.

**Design principle:** *deterministic core, generative edge.* Classification, linking, retrieval and action selection are predictable, testable code and models. The LLM is used only to phrase the reply. A rule-based guardrail checks its output, and a template replaces it when the LLM is unavailable or unsafe.

## 2. Scope

### In scope (hackathon MVP)
| # | Capability | FR |
|---|---|---|
| 1 | Complaint intake API with validation and PII masking | FR-01 |
| 2 | Category classification (5 classes) with confidence; rule-based intent and urgency | FR-02 |
| 3 | Exact duplicate, semantic duplicate and related-incident linking with false-match gating | FR-03 |
| 4 | Evidence retrieval from FAQs, outage bulletins and resolved complaints, with source IDs | FR-04 |
| 5 | Rule-table next-best action that cites evidence | FR-05 |
| 6 | Reply drafting (LLM or template) plus a safety guardrail | FR-06 |
| 7 | Low-confidence and insufficient-evidence fallback to a human or clarification | FR-07 |
| 8 | Append-only audit log and agent decision capture (approve, edit, escalate, clarify) | FR-08 |
| 9 | Offline evaluation script and an operational metrics endpoint with a manual baseline | FR-09 |
| 10 | React agent console: inbox, case view, decision, metrics | — |
| 11 | JWT login for seeded agent and supervisor users (stretch, last in build order) | — |

### Out of scope (stated honestly, future scope)
Automated refunds, plan or account changes, sending messages to customers, real CRM, OSS/BSS or outage feed integration, multi-language complaints (Hindi or Hinglish), voice transcripts, online model retraining, multi-tenant operators, high-availability deployment.

## 3. Requirements

### 3.1 Functional
See `CHOSEN_PROBLEM.md` §3 (FR-01 to FR-11). Every FR maps to one pipeline component (§6).

### 3.2 Non-functional
| Area | Requirement | How the design meets it |
|---|---|---|
| Performance | Pipeline p95 < 1.5 s without the LLM and < 10 s with it, on a laptop. | In-memory models loaded once at startup; SQL pre-filter by time window before similarity; LLM call timeout of 8 s, then template fallback. |
| Security | No secrets in git; passwords hashed; protected endpoints; input treated as untrusted. | `.env` + `.env.example`; bcrypt; JWT bearer; Pydantic validation; parameterized SQL; prompt-injection delimiting plus guardrail. |
| Privacy | Phone numbers, account numbers and emails never stored or sent to the LLM in clear. | `PiiMasker` runs before persistence and before drafting; only masked text is stored. |
| Safety | No invented outage status, refund, deadline or account fact in a draft. | `GuardrailChecker` (rule-based) runs on every draft; on failure, a safe template is used and the case is flagged. |
| Reliability | The demo works with no internet. | `LLMProvider` abstraction with `TemplateProvider` default; embeddings model cached locally, with TF-IDF fallback. |
| Scalability | Single node for the hackathon; clear path to scale (§9). | Stateless API, layered code, swap points for the vector index and the queue. |
| Usability | An agent understands *why* for every suggestion in under 10 s. | Each panel in the case view shows a reason string, the confidence and the source IDs. |
| Traceability | Every suggestion links to the input or a source ID, or says "none available". | `case_evidence` table plus `audit_events`. |
| Testability | Core logic unit-tested; one happy and one failure test per endpoint. | Interfaces at boundaries and in-memory repositories for tests. |
| Configurability | Every threshold, limit and model name is a config value. | `app/core/config.py` (pydantic-settings) reads `.env`. |

## 4. Architecture

**Style:** a modular monolith. One FastAPI process with clear modules (intake, triage pipeline, knowledge, drafting, cases, metrics, auth), one PostgreSQL database and one React single-page app. See ADR-001.

```mermaid
flowchart LR
    subgraph Client["Agent browser"]
        UI["React + Vite + Tailwind<br/>Agent Console"]
    end

    subgraph Backend["FastAPI app (modular monolith)"]
        API["API layer<br/>routers + Pydantic DTOs<br/>JWT auth, error handler"]
        subgraph Pipeline["Triage pipeline (services)"]
            MASK["PiiMasker"]
            CLS["CategoryClassifier<br/>TF-IDF + LogReg<br/>+ intent/urgency rules"]
            DUP["DuplicateDetector<br/>hash + embeddings + gating"]
            RET["EvidenceRetriever<br/>embeddings + metadata filter"]
            POL["ConfidencePolicy"]
            ACT["ActionRecommender<br/>rule table"]
            DRF["ResponseDrafter"]
            GRD["GuardrailChecker"]
        end
        CASE["CaseService<br/>decisions + audit"]
        MET["MetricsService"]
        REPO["Repositories<br/>(psycopg, raw SQL)"]
        EMB["Embedder<br/>MiniLM or TF-IDF fallback"]
    end

    subgraph Data["Storage"]
        PG[("PostgreSQL 15<br/>complaints, triage_results,<br/>links, incidents, knowledge,<br/>drafts, decisions, audit")]
        ART[["Model artefacts<br/>classifier.joblib,<br/>MiniLM cache"]]
    end

    subgraph External["External (optional)"]
        LLM["LLM provider<br/>OpenRouter or Gemini"]
    end

    UI -- "HTTPS JSON + Bearer JWT" --> API
    API --> Pipeline
    API --> CASE
    API --> MET
    MASK --> CLS --> DUP --> RET --> POL --> ACT --> DRF --> GRD
    DUP --> EMB
    RET --> EMB
    CLS -.loads.-> ART
    EMB -.loads.-> ART
    DRF -- "masked text only, 8 s timeout" --> LLM
    DRF -. "fallback" .-> TPL["TemplateProvider"]
    Pipeline --> REPO
    CASE --> REPO
    MET --> REPO
    REPO --> PG
```

## 5. Component responsibilities

| Component | Responsibility (one line) |
|---|---|
| React Agent Console | Lets agents submit or view complaints, inspect each pipeline result with reasons, edit drafts and record decisions; lets supervisors view metrics. |
| API layer (routers) | HTTP only: parses and validates DTOs, checks auth, calls one service method, maps results to responses. No business logic. |
| Error handler middleware | Converts domain exceptions into the standard `{error: {code, message, details}}` shape with correct status codes; logs failures. |
| `TriageService` | Orchestrates the pipeline for one complaint and persists all results in one transaction. |
| `PiiMasker` | Replaces phone numbers, account numbers and emails with tokens such as `[PHONE]` before anything is stored or sent out. |
| `CategoryClassifier` | Predicts the category with a probability; derives intent and urgency with transparent rules; returns top contributing words. |
| `Embedder` | Turns text into a vector (MiniLM sentence-transformer; TF-IDF fallback if the model is unavailable). |
| `DuplicateDetector` | Finds exact duplicates (hash), semantic duplicates (same customer) and related incidents (different customers, same service, area and time window). |
| `IncidentService` | Creates or updates a *suspected* incident when enough related complaints cluster; never marks it confirmed on its own. |
| `EvidenceRetriever` | Returns the top-k approved knowledge items above a score threshold, filtered by category, service, location and validity window. |
| `ConfidencePolicy` | Decides whether the case is confident and evidence-backed or must fall back (clarify or route to human), with a reason. |
| `ActionRecommender` | Picks the next-best action from a declarative rule table; every action carries the evidence IDs it relies on. |
| `ResponseDrafter` | Builds a configurable prompt from masked text, evidence and the chosen action; calls `LLMProvider`. |
| `LLMProvider` (interface) | `OpenRouterProvider`, `GeminiProvider` and `TemplateProvider` (offline default), chosen by config through a factory. |
| `GuardrailChecker` | Rejects drafts that promise refunds, deadlines or fixes, assert outages without a bulletin, or mention numbers not present in the input or evidence. |
| `CaseService` | Records agent decisions (with optimistic concurrency), computes edit distance and triage time, writes audit events. |
| `MetricsService` | Aggregates operational metrics (triage time, acceptance, fallback rate) from decisions and audit events. |
| Repositories | All SQL lives here (parameterized). Services depend on repository interfaces, not on psycopg. |
| Evaluation CLI | `python -m app.evaluation.run` scores the pipeline on the labelled test sets and writes a report. |

## 6. Key user flows

### 6.1 Flow A: a new complaint is triaged (the main flow)

```mermaid
sequenceDiagram
    autonumber
    actor Agent
    participant UI as Agent Console
    participant API as POST /api/v1/complaints
    participant T as TriageService
    participant C as Classifier
    participant D as DuplicateDetector
    participant R as EvidenceRetriever
    participant A as ActionRecommender
    participant DR as ResponseDrafter
    participant G as GuardrailChecker
    participant DB as PostgreSQL
    participant L as LLM (optional)

    Agent->>UI: paste complaint + optional fields
    UI->>API: JSON + Bearer token
    API->>API: validate DTO (422 on error)
    API->>T: triage(ComplaintIn)
    T->>T: mask PII, normalise, hash, embed
    T->>C: classify(masked_text)
    C-->>T: Network 0.91, intent no_service, urgency medium
    T->>DB: candidates in last 72 h, same service
    T->>D: link(complaint, candidates)
    D-->>T: related_incident x3 → suspected incident INC-7
    T->>R: retrieve(text, category, service, location)
    R-->>T: [BUL-JDH-03 0.78, FAQ-NET-02 0.64]
    T->>T: ConfidencePolicy → confident
    T->>A: recommend(...)
    A-->>T: INFORM_KNOWN_OUTAGE cites BUL-JDH-03
    T->>DR: draft(masked_text, evidence, action)
    DR->>L: prompt (timeout 8 s)
    alt LLM ok
        L-->>DR: draft text
    else timeout / error / no key
        DR->>DR: TemplateProvider draft
    end
    DR->>G: check(draft, input, evidence)
    G-->>T: passed or violations (then safe template)
    T->>DB: one transaction: complaint, triage_result, links, incident, evidence, draft, audit
    T-->>API: CaseView
    API-->>UI: 201 Created + case
```

### 6.2 Flow B: agent reviews and decides

```mermaid
sequenceDiagram
    autonumber
    actor Agent
    participant UI as Agent Console
    participant API as POST /complaints/{id}/decision
    participant CS as CaseService
    participant DB as PostgreSQL

    Agent->>UI: edit draft, click "Approve"
    UI->>API: {action: approve, final_text, expected_version: 1}
    API->>CS: decide(id, agent, dto)
    CS->>DB: UPDATE complaints SET status='decided', version=version+1 WHERE id=$1 AND version=$2
    alt 0 rows updated
        CS-->>API: ConflictError
        API-->>UI: 409 already decided / stale
    else 1 row updated
        CS->>CS: edit_distance(draft, final_text), triage_seconds
        CS->>DB: INSERT decision, INSERT audit_event (same transaction)
        CS-->>API: DecisionView
        API-->>UI: 200 OK
    end
```

### 6.3 Flow C: ambiguous complaint falls back

```mermaid
sequenceDiagram
    autonumber
    participant T as TriageService
    participant C as Classifier
    participant R as EvidenceRetriever
    participant P as ConfidencePolicy
    participant DR as ResponseDrafter

    T->>C: classify("It's not working again since yesterday, please do something")
    C-->>T: Network 0.38, Activation 0.27 (margin 0.11)
    T->>R: retrieve(...)
    R-->>T: [] (no item ≥ 0.35)
    T->>P: evaluate(0.38, margin 0.11, evidence 0)
    P-->>T: fallback = CLARIFY, reasons [low_confidence, low_margin, no_evidence]
    T->>DR: draft clarification template (asks which service and since when)
    Note over T: case status = needs_human, urgency kept, no action suggested beyond "clarify"
```

## 7. Tech stack

| Layer | Choice | Why | Alternatives considered |
|---|---|---|---|
| Language (backend) | Python 3.13 | The ML and NLP ecosystem (scikit-learn, sentence-transformers) is native; the CLAUDE.md rule says Python for AI-heavy work. | TypeScript/Node (weak ML libraries; would need a second Python service). |
| Web framework | FastAPI + Pydantic v2 | Validation at the boundary from type hints, automatic OpenAPI docs, dependency injection for swap points; already used. | Flask (manual validation, no OpenAPI); Express (wrong language for the ML). |
| Database | PostgreSQL 15 (installed, running) | Relational data with real relationships (complaint, links, incident, decision), constraints, transactions and JSONB for flexible audit payloads. | MongoDB (weak cross-entity constraints, which audit needs); SQLite (no concurrent writers, weaker types; acceptable fallback). |
| DB access | psycopg 3 + raw parameterized SQL in repositories ⚠️ NEW TECH (small: driver only) | Teams know SQL; no ORM learning curve; the repository pattern hides it. | SQLAlchemy ORM ⚠️ (learning curve in 4 h); asyncpg (async complexity for no gain at this volume). |
| Classifier | scikit-learn TF-IDF (word 1–2 grams + char 3–5 grams) + Logistic Regression | Trains in seconds, gives probabilities (confidence), explainable through top-weighted words, runs offline. | Keyword rules only (brittle; used as a *baseline* in evaluation); LLM zero-shot (slow, costly, non-deterministic, needs internet). |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` (384-dim, CPU) ⚠️ NEW TECH (library; concept known from the RAG project) | Captures paraphrases ("no internet" and "data not working") that TF-IDF misses; small and fast on CPU. | Provider embeddings API (needs internet, data leaves the laptop); TF-IDF cosine (kept as offline fallback). |
| Vector search | In-memory NumPy cosine over a SQL-pre-filtered candidate set; vectors stored as `REAL[]` in Postgres | At most a few thousand vectors, so exact search takes milliseconds; nothing extra to install. | Qdrant (known, but one more container to run); pgvector ⚠️ (extension install on Windows is risky in 4 h). Both are the scale path. |
| LLM | `LLMProvider` interface: OpenRouter or Gemini; `TemplateProvider` default | The CLAUDE.md rule requires a provider abstraction with a mock fallback; the demo cannot depend on Wi-Fi. | Hard-wired single provider (fragile); no LLM at all (templates only; less natural replies, still safe). |
| Auth | JWT (PyJWT) + bcrypt, seeded users | Already built JWT auth in Express; stateless and simple. | Server sessions (needs a session store); API key (no user identity for the audit). |
| Frontend | React + Vite + TypeScript + Tailwind | Squad's strongest UI stack; fast dev server. | Streamlit ⚠️ (fast but weak for a multi-page agent workflow, and nobody knows it); plain HTML (slow to build). |
| Testing | pytest + FastAPI TestClient; Vitest optional for UI | Known; TestClient allows endpoint tests with in-memory repositories. | unittest (more boilerplate). |
| Packaging | `.venv` + `requirements.txt`; Docker Compose as stretch | Fastest local start; Docker known but adds a build step on demo day. | Docker-only (slower iteration). |

## 8. Cross-cutting concerns

- **Errors:** domain exceptions (`ValidationFailed`, `NotFound`, `Conflict`, `Unauthorized`, `Forbidden`, `DependencyUnavailable`) are mapped centrally. The response shape is always `{"error": {"code", "message", "details"}}`.
- **Logging:** structured logs at startup (config summary without secrets, model versions), per request (id, path, status, ms), and for business events (incident suspected, guardrail violation, fallback used).
- **Config:** one `Settings` object; every threshold is named (for example `SEMANTIC_DUP_THRESHOLD=0.85`). Changing a parameter in front of the panel is a one-line `.env` edit.
- **Time:** all timestamps are stored as `timestamptz` in UTC and displayed in IST by the UI. Complaints with a future `reported_at` beyond a clock-skew allowance are rejected.
- **Untrusted input:** complaint text is wrapped in delimiters in prompts and never treated as instructions. The guardrail is the second line of defence.

## 9. Scaling beyond the hackathon (future scope)

| Pressure | What we would add |
|---|---|
| High complaint volume (for example 100k/day) | Make intake asynchronous: the API stores the complaint and publishes to a queue (RabbitMQ, already used in a past project); triage workers consume it. The UI shows "processing", then updates over WebSocket (Socket.IO). |
| Many concurrent agents | Stateless API behind a load balancer with N replicas; JWT means no sticky sessions; connection pooling (PgBouncer). |
| Vector search beyond about 100k items | Move to pgvector (HNSW index) or Qdrant with an approximate nearest-neighbour index; swap via the `VectorIndex` interface. |
| Read-heavy dashboards | Postgres read replica; pre-aggregated metrics tables refreshed by a scheduled job; Redis cache for KB items. |
| Model quality drift | Use agent edits and decisions as labelled feedback; retrain weekly; model registry (MLflow); shadow-deploy new models and compare. |
| Microservices (only if teams or scale demand it) | Split along existing module lines: Intake, Triage Engine, Knowledge, Drafting, Case Management, Analytics. The module boundaries and interfaces already exist, so the split is mechanical. |
| Audit table growth | Partition `audit_events` by month and archive cold partitions. |
| Multi-language | Multilingual embedding model plus a language-detection step; per-language classifier. |
| Real outage data | Integrate a network operations (NOC/OSS) outage API as a new `KnowledgeSource` implementation. Suspected incidents become confirmable. |

## 10. Risks and mitigations

| Risk | Mitigation |
|---|---|
| No real dataset; metrics on synthetic data look too good | A separate hand-written "hard" test set; report both; label the limitation in the report. |
| MiniLM download fails on hackathon Wi-Fi | Pre-download tonight into `models/`; TF-IDF fallback embedder. |
| LLM quota or network failure in the demo | `LLM_PROVIDER=template` by default for the demo; the live LLM is shown only if the network is healthy. |
| Postgres trouble on the demo laptop | Repository interface makes an SQLite or in-memory fallback possible; seed script is idempotent. |
| Scope creep | MVP order: intake, classify, retrieve, action, template draft, UI. Then duplicates, guardrail, audit and decisions, evaluation, then auth and LLM. |
