# TriageAssist: Telecom Complaint Triage and Response Assistant

TriageAssist helps a telecom support agent handle a flood of customer complaints. For each complaint it
masks personal data, classifies the problem (category, intent, urgency, confidence), links duplicates and
possible network incidents, retrieves approved knowledge as evidence, recommends a next action with a
rule table, and drafts a reply that passes a safety guardrail. **A human agent always makes the final
decision**; every step is audited and measured.

> Status: Steps 0 to 2 complete: `POST /api/v1/complaints` runs the pipeline (masking, classification, evidence,
> action, guarded draft) and `GET /complaints` lists cases. Duplicate/incident linking, login and decisions come in Steps 3 and 4; until then many tests show `SKIPPED (not implemented yet)`, which is intended.

## Architecture (modular monolith)

```mermaid
flowchart LR
    UI[React console] -->|JSON over HTTP| API[FastAPI routes]
    API --> TS[TriageService]
    API --> CS[CaseService]
    TS --> M[Masking + normalise]
    TS --> C[Classifier + urgency]
    TS --> L[Duplicate and incident linking]
    TS --> R[Evidence retrieval]
    TS --> P[Confidence policy + action rules]
    TS --> D[Drafter: LLM or template]
    D --> G[Guardrail]
    TS --> DB[(Repositories: PostgreSQL or memory)]
    CS --> DB
    D -.optional.-> LLM[OpenRouter / Gemini]
```

Layers: routes (HTTP only) → services (business logic) → repositories (data access). Every swap point
(storage, embedder, LLM provider, classifier) is an interface chosen in `app/core/container.py`.
Design documents: `docs/01-design/` (HLD, LLD, API, DATA_MODEL, DATASET_AND_EVALUATION).

## How to run

Requires Python 3.11+ (tested on 3.13). No database, internet or model download is needed for the tests.

```powershell
cd backend
./setup.ps1                  # creates .venv and installs requirements
.venv\Scripts\activate
python -m pytest             # whole suite
```

Start the API (health check only until Step 2 wires the pipeline) and the console:

```powershell
cd backend
.venv\Scripts\activate
python -m scripts.generate_dataset      # 250 synthetic labelled complaints -> data/
python -m app.ml.train_classifier       # trains and saves models/classifier.joblib
uvicorn app.main:app --reload           # http://127.0.0.1:8000/api/v1/health
```

```powershell
cd frontend
npm install
npm run dev                             # http://localhost:5173 (sample data while VITE_USE_MOCK is not false)
```

Optional PostgreSQL (default is in-memory): create databases `triage` and `triage_test`, set `STORAGE=postgres`,
`DATABASE_URL` and the seed passwords in `backend/.env`, then run `python -m scripts.init_db` and
`python -m scripts.seed`. To run the storage tests against Postgres:
`$env:TEST_DATABASE_URL="postgresql://USER:PASSWORD@localhost:5432/triage_test"; python -m pytest tests/m2_data`.
Configuration lives in `backend/.env.example` (copy to `.env`); every threshold and limit is a named setting in
`backend/app/core/config.py`.

## How to test (per team member)

Each member has one test folder using only in-memory data and `backend/tests/sample_data/*.json`:

| Member | Area | Command (from `backend/`) |
|---|---|---|
| M1 | Platform, API, orchestration | `python -m pytest tests/m1_platform -v` |
| M2 | Data, cases, auth, console | `python -m pytest tests/m2_data -v` |
| M3 | ML, masking, linking, evaluation | `python -m pytest tests/m3_ml -v` |
| M4 | Knowledge, actions, drafting, safety | `python -m pytest tests/m4_safety -v` |

Tests marked `postgres` need a local PostgreSQL and are skipped otherwise.

## API summary (full contract in `docs/01-design/API.md`)

| Method and path | Purpose |
|---|---|
| `POST /auth/login` | Agent login, returns a JWT |
| `POST /complaints` | Submit a complaint, returns the triaged case |
| `GET /complaints`, `GET /complaints/{id}` | Inbox (paged) and case detail |
| `POST /complaints/{id}/decision` | Approve, edit-approve or reject the draft (409 on stale version) |
| `GET /complaints/{id}/audit` | Audit trail |
| `GET /incidents`, `GET /incidents/{id}` | Suspected incidents |
| `GET /knowledge/search` | Search approved knowledge |
| `GET /metrics/operational`, `/metrics/evaluation` | Operational and model metrics |
| `GET /health` | Liveness |

Errors always use `{ "error": { "code", "message", "details" } }`.

## Key assumptions

- Complaints are English or lightly mixed English text; the data is synthetic and labelled by us.
- A suspected incident is never "confirmed" automatically; only a person can do that.
- The reply never promises refunds, restoration times or account changes; the guardrail enforces this.
- The LLM is optional: with no key or no internet the template provider produces the draft.

## Future scope

Split into services (triage, cases, knowledge) behind a queue, pgvector or Qdrant for retrieval, a real
outage feed to confirm incidents, multilingual models, and fine-tuned classifiers on real data.
