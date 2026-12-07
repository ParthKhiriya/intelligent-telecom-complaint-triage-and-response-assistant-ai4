# Low-Level Design

## 1. Repository layout

```
triage-assist/
├── backend/
│   ├── app/
│   │   ├── main.py                    # create_app(): wiring, middleware, routers, startup model loading
│   │   ├── core/
│   │   │   ├── config.py              # Settings (pydantic-settings) – every threshold lives here
│   │   │   ├── errors.py              # domain exceptions + exception handlers → {error:{code,message,details}}
│   │   │   ├── logging.py             # structured logger, request-id middleware
│   │   │   ├── security.py            # bcrypt hash/verify, JWT encode/decode
│   │   │   └── container.py           # Factory: builds concrete implementations from Settings (DI root)
│   │   ├── api/
│   │   │   ├── deps.py                # get_current_agent, require_role, get_services
│   │   │   ├── routes_auth.py
│   │   │   ├── routes_complaints.py
│   │   │   ├── routes_incidents.py
│   │   │   ├── routes_knowledge.py
│   │   │   └── routes_metrics.py
│   │   ├── schemas/                   # DTOs (Pydantic): ComplaintIn, CaseView, DecisionIn, ...
│   │   ├── domain/                    # plain dataclasses + enums: Category, Urgency, ActionCode, LinkType
│   │   ├── triage/                    # the pipeline – each file one responsibility
│   │   │   ├── service.py             # TriageService (orchestrator)
│   │   │   ├── masking.py             # PiiMasker
│   │   │   ├── normalize.py           # normalize_text, text_hash, normalize_location
│   │   │   ├── classifier.py          # CategoryClassifier + IntentRules + UrgencyRules
│   │   │   ├── linking.py             # DuplicateDetector + IncidentService
│   │   │   ├── retrieval.py           # EvidenceRetriever
│   │   │   ├── policy.py              # ConfidencePolicy
│   │   │   ├── actions.py             # ActionRecommender + ACTION_RULES table
│   │   │   ├── drafting.py            # ResponseDrafter
│   │   │   └── guardrail.py           # GuardrailChecker + rules
│   │   ├── ml/
│   │   │   ├── embedder.py            # Embedder protocol, MiniLmEmbedder, TfidfEmbedder
│   │   │   ├── vector_index.py        # VectorIndex protocol, InMemoryVectorIndex
│   │   │   └── train_classifier.py    # CLI: trains + saves models/classifier.joblib
│   │   ├── llm/
│   │   │   ├── base.py                # LLMProvider protocol, LLMError
│   │   │   ├── template_provider.py
│   │   │   ├── openrouter_provider.py
│   │   │   └── gemini_provider.py
│   │   ├── cases/
│   │   │   ├── service.py             # CaseService (decisions, audit reads)
│   │   │   └── metrics.py             # MetricsService
│   │   ├── repositories/
│   │   │   ├── base.py                # Protocols: ComplaintRepo, KnowledgeRepo, AuditRepo, ...
│   │   │   ├── postgres/              # psycopg implementations (raw parameterized SQL)
│   │   │   └── memory/                # in-memory implementations (tests, DB-less fallback)
│   │   ├── evaluation/
│   │   │   ├── run.py                 # python -m app.evaluation.run → reports/
│   │   │   ├── metrics.py             # accuracy, macro-F1, confusion, precision@k, recall@k
│   │   │   └── baseline_rules.py      # keyword-rules baseline classifier
│   │   └── prompts/
│   │       ├── draft_v1.txt           # configurable prompt (PROMPT_VERSION=draft_v1)
│   │       └── templates.yaml         # safe reply templates per action_code
│   ├── db/schema.sql
│   ├── scripts/
│   │   ├── init_db.py                 # apply schema (idempotent)
│   │   ├── generate_dataset.py        # synthetic labelled complaints (seeded RNG)
│   │   └── seed.py                    # load KB + seed complaints + users
│   ├── data/
│   │   ├── kb/faqs.json, bulletins.json, resolved.json
│   │   ├── complaints_labelled.jsonl  # generated
│   │   ├── hard_test.jsonl            # hand-written
│   │   └── duplicate_pairs.jsonl
│   ├── models/                        # classifier.joblib, MiniLM cache (git-ignored)
│   ├── reports/                       # eval outputs (git-ignored except a committed sample)
│   ├── tests/unit/…, tests/api/…
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/client.ts              # fetch wrapper: base URL, token, error-shape parsing
│   │   ├── types.ts                   # mirrors API DTOs
│   │   ├── pages/ Login.tsx, Inbox.tsx, CaseDetail.tsx, NewComplaint.tsx, Metrics.tsx
│   │   └── components/ ClassificationCard, LinksPanel, EvidenceList, ActionCard, DraftEditor, DecisionBar, AuditTimeline
│   └── .env.example                   # VITE_API_BASE_URL
├── docs/01-design/…
└── README.md
```

## 2. Class diagram (core)

```mermaid
classDiagram
    class TriageService {
        +triage(ComplaintIn) CaseView
        -_persist(ctx) 
    }
    class PiiMasker { +mask(text) MaskResult }
    class CategoryClassifier { +predict(text) Classification }
    class IntentRules { +infer(category, text) str }
    class UrgencyRules { +infer(category, text, related_count) Urgency, reasons }
    class DuplicateDetector { +find_links(complaint, candidates) list~Link~ }
    class IncidentService { +attach_or_create(complaint, links) Incident? }
    class EvidenceRetriever { +retrieve(text_vec, filters) list~Evidence~ }
    class ConfidencePolicy { +evaluate(cls, evidence) PolicyResult }
    class ActionRecommender { +recommend(ctx) SuggestedAction }
    class ResponseDrafter { +draft(ctx) Draft }
    class GuardrailChecker { +check(draft, source_texts, evidence) GuardrailResult }

    class Embedder { <<interface>> +embed(texts) ndarray; +name }
    class MiniLmEmbedder
    class TfidfEmbedder
    class VectorIndex { <<interface>> +add(ids, vecs); +search(vec, k, allowed_ids) }
    class InMemoryVectorIndex
    class LLMProvider { <<interface>> +generate(request DraftRequest, timeout) str; +name }
    class TemplateProvider
    class OpenRouterProvider
    class GeminiProvider
    class ComplaintRepository { <<interface>> }
    class KnowledgeRepository { <<interface>> }
    class AuditRepository { <<interface>> }
    class UnitOfWork { <<interface>> +begin() ; +commit() ; +rollback() }

    TriageService --> PiiMasker
    TriageService --> CategoryClassifier
    CategoryClassifier --> IntentRules
    CategoryClassifier --> UrgencyRules
    TriageService --> DuplicateDetector
    TriageService --> IncidentService
    TriageService --> EvidenceRetriever
    TriageService --> ConfidencePolicy
    TriageService --> ActionRecommender
    TriageService --> ResponseDrafter
    ResponseDrafter --> LLMProvider
    ResponseDrafter --> GuardrailChecker
    TriageService --> Embedder
    DuplicateDetector --> Embedder
    EvidenceRetriever --> VectorIndex
    TriageService --> UnitOfWork
    TriageService --> ComplaintRepository
    TriageService --> AuditRepository
    EvidenceRetriever --> KnowledgeRepository
    Embedder <|.. MiniLmEmbedder
    Embedder <|.. TfidfEmbedder
    VectorIndex <|.. InMemoryVectorIndex
    LLMProvider <|.. TemplateProvider
    LLMProvider <|.. OpenRouterProvider
    LLMProvider <|.. GeminiProvider
```

## 3. Pipeline algorithm (TriageService.triage)

```
1  dto validated by Pydantic at the API boundary
2  masked = PiiMasker.mask(dto.text)                      # regexes: phone, account, email, UPI ref
3  norm = normalize_text(masked.text); h = sha256(norm)
4  vec = Embedder.embed([masked.text])  (on failure: vec=None, log, continue)
5  cls = CategoryClassifier.predict(masked.text)         # probs, margin, top_terms
6  candidates = ComplaintRepo.recent(service, window=DUPLICATE_WINDOW_HOURS)
7  links = DuplicateDetector.find_links(new, candidates)  # rules in §4
8  incident = IncidentService.attach_or_create(new, links)
9  cls.urgency = UrgencyRules.infer(cls.category, text, related_count)
10 evidence = EvidenceRetriever.retrieve(vec, category, service, location, reported_at)
11 policy = ConfidencePolicy.evaluate(cls, evidence)      # needs_human + reasons
12 action = ActionRecommender.recommend(cls, links, incident, evidence, policy)
13 draft = ResponseDrafter.draft(masked.text, action, evidence, policy)  # LLM or template, then guardrail
14 with UnitOfWork: insert complaint, triage_result, links, incident, evidence, drafts, audit events
15 return CaseView
```

## 4. Key rules (all thresholds in config)

**Duplicate and incident linking** (for each candidate c in the time window, same service):
| Link type | Conditions |
|---|---|
| `exact_duplicate` | same `customer_ref` AND same `text_hash` AND within `DUPLICATE_WINDOW_HOURS` (72) |
| `semantic_duplicate` | same `customer_ref` AND cosine ≥ `SEMANTIC_DUP_THRESHOLD` (0.85) AND same predicted category |
| `related_incident` | different (or missing) customer AND same `service` AND same `location_norm` AND within `INCIDENT_WINDOW_HOURS` (6) AND cosine ≥ `RELATED_THRESHOLD` (0.70) AND same predicted category |
| no link | anything else, for example the same keyword but a different category, area or time |

`duplicate_of` always points at the earliest original. An incident is created when related complaints (including the new one) reach `INCIDENT_MIN_COMPLAINTS` (3). Status is always `suspected`.

**ConfidencePolicy:** `needs_human` if any of: `confidence < CATEGORY_MIN_CONFIDENCE (0.60)`; `margin < CATEGORY_MIN_MARGIN (0.15)`; no evidence ≥ `EVIDENCE_MIN_SCORE (0.35)` **and** category ≠ Other; `text` shorter than `MIN_INFORMATIVE_TOKENS (4)` after masking; category = `Other`.
Fallback type: `CLARIFY` when the text is vague (low confidence or few tokens); `ROUTE_TO_HUMAN` when confident but lacking evidence, or when an escalation signal is present (for example "legal", "consumer court", "harassment").

**ActionRecommender rule table** (first match wins, ordered):
| # | When | Action code | Cites |
|---|---|---|---|
| 1 | policy = CLARIFY | `ASK_CLARIFICATION` | none |
| 2 | policy = ROUTE_TO_HUMAN | `ROUTE_TO_AGENT` | none |
| 3 | exact or semantic duplicate of an open case | `MERGE_WITH_EXISTING` | original case ID |
| 4 | Network AND active bulletin matches area and service | `INFORM_KNOWN_OUTAGE` | bulletin |
| 5 | Network AND suspected incident (≥3) AND no bulletin | `ESCALATE_SUSPECTED_OUTAGE` (to NOC) | incident ID |
| 6 | Network AND FAQ evidence | `GUIDE_TROUBLESHOOTING` | FAQ |
| 7 | Recharge AND FAQ evidence | `VERIFY_RECHARGE_TRANSACTION` | FAQ |
| 8 | Billing AND FAQ evidence | `EXPLAIN_OR_ESCALATE_BILLING` | FAQ |
| 9 | Activation AND FAQ evidence | `GUIDE_ACTIVATION_STEPS` | FAQ |
| 10 | otherwise | `ROUTE_TO_AGENT` | none |

There is deliberately **no** refund, credit or plan-change action.

**Guardrail rules** (regex plus logic, case-insensitive):
| Rule | Fails when |
|---|---|
| `refund_promise` | refund, cashback, compensation, waive, credit your account, reverse the charge |
| `time_commitment` | within N hours/days, by today/tomorrow/tonight, in N minutes, "will be fixed/restored/resolved" |
| `unsupported_outage_claim` | outage, maintenance, tower down, network issue in your area, **and** no bulletin in the evidence |
| `unsupported_number` | any amount, date or number in the draft that is not in the masked input or the evidence |
| `pii_leak` | a phone, email or account pattern in the draft |
| `account_action_claim` | "we have activated/changed/upgraded/updated your" |

## 5. Interfaces and swap points

| Swap point | Interface | Implementations | Selected by |
|---|---|---|---|
| Embeddings | `Embedder` | `MiniLmEmbedder`, `TfidfEmbedder` | `EMBEDDER=minilm\|tfidf` (auto-fallback to tfidf if the model fails to load) |
| Vector search | `VectorIndex` | `InMemoryVectorIndex` (future: `QdrantVectorIndex`, `PgVectorIndex`) | `VECTOR_INDEX=memory` |
| LLM | `LLMProvider` | `TemplateProvider`, `OpenRouterProvider`, `GeminiProvider` | `LLM_PROVIDER=template\|openrouter\|gemini` |
| Persistence | `*Repository` + `UnitOfWork` | `postgres/…`, `memory/…` | `STORAGE=postgres\|memory` |
| Classifier | `Classifier` protocol | `SklearnClassifier`, `KeywordRulesClassifier` (baseline) | `CLASSIFIER=sklearn\|rules` |
| Prompt | file on disk | `prompts/draft_v1.txt` | `PROMPT_VERSION` |

All wiring happens in `core/container.py`. **Adding technology B = write one class + change one env value.**

## 6. Design patterns used and why

| Pattern | Where | Why |
|---|---|---|
| **Pipeline / Chain of steps** | `TriageService` calling small step classes | Each FR is one step; each is testable and explainable alone; steps can be reordered. |
| **Strategy** | `Embedder`, `LLMProvider`, `Classifier`, `VectorIndex` | Swap the algorithm or provider without touching callers; enables offline mode. |
| **Factory** | `core/container.py` | One place maps config values to concrete classes. |
| **Repository** | `repositories/` | Services never see SQL; tests use in-memory repositories; storage is swappable. |
| **Unit of Work** | `UnitOfWork` wraps a psycopg transaction | All rows for one case commit or roll back together. |
| **DTO** | `schemas/` (Pydantic) | Boundary validation, a stable API contract separate from internal domain objects. |
| **Rule table (data-driven rules)** | `ACTION_RULES`, guardrail rules | Rules are reviewable as data, easy to change live, and auditable. |
| **Dependency Injection** | FastAPI `Depends` + container | Routes get services; tests override them. |
| **Optimistic locking** | `complaints.version` | Prevents two agents from deciding the same case without holding DB locks. |
| **Null Object / graceful degradation** | `TemplateProvider`, `TfidfEmbedder` | The system keeps working when an optional dependency is missing. |

## 7. Error-handling strategy
- Domain exceptions live in `core/errors.py`: `ValidationFailed (422)`, `NotFound (404)`, `Conflict (409)`, `Unauthenticated (401)`, `Forbidden (403)`, `PayloadTooLarge (413)`, `DependencyUnavailable (503)`. Pydantic's `RequestValidationError` is re-shaped into our error format with a per-field `details` list.
- A catch-all handler logs the stack trace with the request ID and returns a generic `500 INTERNAL_ERROR`; no internals leak.
- **Optional dependency failures are not errors.** If the LLM, the embedder or a single retrieval call fails, the step degrades (template, TF-IDF, empty evidence). The failure is logged and recorded in audit and in `fallback_reasons`.
- **Required dependency failures** (the DB) mean the transaction rolls back and the API returns 503, so nothing is half-saved.

## 8. Config strategy
`core/config.py` defines a `Settings(BaseSettings)` with typed fields and defaults, loaded from the environment and `.env`. Groups: server (`API_PORT=8000`, `CORS_ORIGINS`), DB (`DATABASE_URL`, `DB_POOL_SIZE=5`), auth (`AUTH_ENABLED`, `JWT_SECRET`, `JWT_EXPIRY_MINUTES=60`), validation (`TEXT_MIN_LEN=10`, `TEXT_MAX_LEN=2000`, `MAX_BODY_BYTES=16384`, `CLOCK_SKEW_MINUTES=5`, `MAX_COMPLAINT_AGE_DAYS=30`), pipeline thresholds (§4), retrieval (`EVIDENCE_TOP_K=3`, `EVIDENCE_MIN_SCORE=0.35`), LLM (`LLM_PROVIDER=template`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS=8`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `PROMPT_VERSION=draft_v1`), paging (`PAGE_SIZE_DEFAULT=20`, `PAGE_SIZE_MAX=100`). Startup logs the effective config with secrets redacted. `.env.example` lists every key with placeholders.

## 9. Testing strategy
| Level | What | Tooling |
|---|---|---|
| Unit | `PiiMasker` (Indian mobile formats, +91, spaced digits, emails); `normalize`; `IntentRules`; `UrgencyRules`; `DuplicateDetector` with a fake embedder returning fixed vectors (exact, semantic, related, hard negative); `ConfidencePolicy` boundaries (0.59 / 0.60); `ActionRecommender` table order; `GuardrailChecker` (each rule: pass and fail); `TemplateProvider` | pytest |
| Service | `TriageService` end to end with memory repositories, `TfidfEmbedder` and `TemplateProvider`: normal, duplicate and ambiguous worked examples | pytest |
| API | Per endpoint: one happy path plus key failures (422 bad field, 404 unknown ID, 409 double decision, 401 no token, 403 agent on metrics) | FastAPI `TestClient` with dependency overrides |
| Evaluation | `python -m app.evaluation.run`: classification, duplicates, fallback, guardrail on labelled sets; the report is committed as a sample | custom script |
| Manual | Demo script walkthrough of the three examples | — |

Tests must pass before every commit.
