# Data Model

PostgreSQL 15. Every timestamp is `timestamptz` and stored in UTC. Primary keys are UUIDs (`gen_random_uuid()`, built in since PG13) except knowledge items, which use human-readable source IDs that can be cited (for example `FAQ-NET-02`). The schema lives in `backend/db/schema.sql` and is applied by `scripts/init_db.py`, which is idempotent.

**Core idea:** keep *facts* (what the customer said, what the agent decided) separate from *machine opinions* (classification, links, evidence, drafts). Opinions can then be recomputed or versioned without touching facts, and the audit trail shows clearly which is which.

```mermaid
erDiagram
    AGENTS ||--o{ DECISIONS : makes
    COMPLAINTS ||--|| TRIAGE_RESULTS : "has one"
    COMPLAINTS ||--o{ COMPLAINT_LINKS : "links from"
    COMPLAINTS ||--o{ COMPLAINT_LINKS : "links to"
    INCIDENTS ||--o{ COMPLAINTS : groups
    COMPLAINTS ||--o{ CASE_EVIDENCE : cites
    KNOWLEDGE_ITEMS ||--o{ CASE_EVIDENCE : "cited by"
    COMPLAINTS ||--o{ DRAFTS : has
    COMPLAINTS ||--o| DECISIONS : "decided by"
    COMPLAINTS ||--o{ AUDIT_EVENTS : logs

    AGENTS {
        uuid id PK
        text email UK
        text password_hash
        text role "agent | supervisor"
        timestamptz created_at
    }
    COMPLAINTS {
        uuid id PK
        text customer_ref "nullable, CUST-digits"
        text channel "app|web|email|chat|call_note"
        text service "mobile_data|voice|sms|broadband|prepaid|postpaid|other"
        text location_raw
        text location_norm
        timestamptz reported_at
        timestamptz received_at
        text text_masked
        char64 text_hash
        real_array embedding "384 floats"
        text status "triaged|needs_human|decided"
        uuid incident_id FK
        uuid duplicate_of FK
        int version "optimistic lock"
    }
    TRIAGE_RESULTS {
        uuid complaint_id PK,FK
        text category
        real category_confidence
        real category_margin
        jsonb category_scores
        text intent
        text urgency "low|medium|high"
        text_array urgency_reasons
        bool needs_human
        text_array fallback_reasons
        text action_code
        text action_text
        text_array action_evidence_ids
        text model_version
        int processing_ms
    }
    COMPLAINT_LINKS {
        uuid complaint_id PK,FK
        uuid related_complaint_id PK,FK
        text link_type "exact_duplicate|semantic_duplicate|related_incident"
        real similarity
        text reason
    }
    INCIDENTS {
        uuid id PK
        text category
        text service
        text location_norm
        text status "suspected|confirmed|resolved"
        int complaint_count
        timestamptz first_seen_at
        timestamptz last_seen_at
        text bulletin_id FK
    }
    KNOWLEDGE_ITEMS {
        text id PK "FAQ-NET-02"
        text type "faq|outage_bulletin|resolved_complaint"
        text title
        text body
        text category
        text service
        text location_norm
        timestamptz valid_from
        timestamptz valid_to
        bool approved
        real_array embedding
    }
    CASE_EVIDENCE {
        uuid complaint_id PK,FK
        text knowledge_id PK,FK
        int rank
        real score
    }
    DRAFTS {
        uuid id PK
        uuid complaint_id FK
        text provider "template|openrouter|gemini"
        text prompt_version
        text text
        bool guardrail_passed
        jsonb guardrail_violations
        timestamptz created_at
    }
    DECISIONS {
        uuid id PK
        uuid complaint_id FK,UK
        uuid agent_id FK
        text action "approve|edit_approve|escalate|request_clarification|reject_draft"
        text final_text
        bool edited
        int edit_distance
        int triage_seconds
        timestamptz decided_at
    }
    AUDIT_EVENTS {
        bigint id PK
        uuid complaint_id FK
        text actor "system or agent uuid"
        text event_type
        jsonb payload
        timestamptz created_at
    }
```

## Tables

### `agents`
| Field | Type | Constraints | Why |
|---|---|---|---|
| id | UUID | PK | Not guessable, unlike serial IDs. |
| email | TEXT | NOT NULL, UNIQUE, lower-cased on insert | Login identifier. UNIQUE prevents duplicate accounts. |
| password_hash | TEXT | NOT NULL | bcrypt hash, never plaintext. |
| role | TEXT | NOT NULL, CHECK in (`agent`, `supervisor`) | Supervisors can view metrics. |
| created_at | TIMESTAMPTZ | DEFAULT now() | |

Seeded users: one agent and one supervisor (credentials in `.env.example` placeholders).

### `complaints`: facts from the customer
| Field | Type | Constraints | Why |
|---|---|---|---|
| id | UUID | PK | |
| customer_ref | TEXT | NULL, CHECK `~ '^CUST-[0-9]{4,10}$'` | Synthetic ID; needed to tell duplicates (same customer) from incidents (different customers). |
| channel | TEXT | NOT NULL, CHECK enum | Reporting only. |
| service | TEXT | NOT NULL DEFAULT 'other', CHECK enum | Gates duplicate and incident linking. |
| location_raw | TEXT | NULL, max 100 | As typed. |
| location_norm | TEXT | NULL | Lower-case, trimmed, alias-mapped ("Sardarpura, Jodhpur" becomes "jodhpur/sardarpura"). Used for matching. |
| reported_at | TIMESTAMPTZ | NOT NULL | When the customer says the problem happened or was reported (defaults to received time). |
| received_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | Start of triage-time measurement. |
| text_masked | TEXT | NOT NULL, length 10–2000 | Only masked text is stored (privacy NFR). |
| text_hash | CHAR(64) | NOT NULL | SHA-256 of normalised masked text, for exact-duplicate lookup. |
| embedding | REAL[] | NULL | 384-dim vector; NULL if embedding failed (pipeline continues). |
| status | TEXT | NOT NULL, CHECK in (`triaged`, `needs_human`, `decided`) | Inbox filter. |
| incident_id | UUID | FK incidents(id) NULL | |
| duplicate_of | UUID | FK complaints(id) NULL | Points to the *original* complaint, never to another duplicate. |
| version | INT | NOT NULL DEFAULT 1 | Optimistic concurrency for decisions. |
| created_at, updated_at | TIMESTAMPTZ | | |

Indexes:
- `(customer_ref, text_hash)` for the exact-duplicate lookup (O(log n)).
- `(service, received_at DESC)` for the candidate window query used by semantic linking.
- `(status, received_at DESC)` for the inbox list with pagination.
- `(incident_id)` for incident detail.

### `triage_results`: machine opinion, 1:1 with complaint
Holds category, confidence, margin, `category_scores` (JSONB of all 5 probabilities), intent, urgency plus reasons, `top_terms` (TEXT[], the words that drove the category, shown to the agent), `needs_human` plus `fallback_reasons`, the chosen action plus cited evidence IDs, `model_version` and `processing_ms`. It is a separate table so that reprocessing with a new model can be versioned later (future scope: make the PK `(complaint_id, model_version)`). CHECK constraints enforce the category, urgency and action enums. Index: `(category, urgency)` for inbox filters.

### `complaint_links`
Composite PK `(complaint_id, related_complaint_id)` prevents the same link twice. A `CHECK (complaint_id <> related_complaint_id)` stops self-links. `similarity` (0–1) and a human-readable `reason` (for example "same customer, same text hash") are stored so the UI can explain every link.

### `incidents`
A suspected cluster of related complaints. The status starts as `suspected`; the system **never** sets `confirmed`. Only a person or a future outage feed can do that. A partial index `(service, location_norm, last_seen_at) WHERE status <> 'resolved'` finds the open incident to attach new complaints to. `complaint_count` is updated in the same transaction as the complaint insert, using `UPDATE … SET complaint_count = complaint_count + 1`, which is atomic.

### `knowledge_items`: approved evidence
The human-readable ID is the citation the agent sees. `approved = false` items are never retrieved. Bulletins carry `valid_from` and `valid_to`, and retrieval only returns items whose window covers the complaint's `reported_at`. Index: `(type, category)`. Embeddings are computed at seed time and loaded into memory at startup.

### `case_evidence`
Join table between a complaint and the knowledge items retrieved for it, with rank and score. This is what makes "every suggestion links to a source ID" queryable.

### `drafts`
More than one draft can exist per complaint (for example an LLM draft rejected by the guardrail, then a template draft). We keep both for audit. `guardrail_violations` is JSONB, for example `[{"rule":"refund_promise","match":"full refund"}]`.

### `decisions`
`UNIQUE(complaint_id)` guarantees one final decision per complaint, the database-level guard against double decisions. `edited`, `edit_distance` and `triage_seconds` feed FR-09 metrics.

### `audit_events`: append-only log
`BIGSERIAL` PK, so ordering is cheap. The application role has INSERT and SELECT only (no UPDATE or DELETE; future scope: enforce with a DB role). Event types: `complaint_received`, `pii_masked`, `classified`, `linked`, `incident_suspected`, `evidence_retrieved`, `fallback_triggered`, `action_suggested`, `draft_generated`, `guardrail_failed`, `decision_recorded`. Index `(complaint_id, created_at)`.

## Why these choices

- **Relational, not documents:** the core questions ("all complaints in incident X", "evidence cited by decisions that agents edited") are joins. Foreign keys and UNIQUE constraints enforce the rules the audit trail depends on.
- **JSONB only where the shape varies:** category score maps, guardrail violations and audit payloads. Everything we filter on is a typed column.
- **Embeddings as `REAL[]`** rather than pgvector: no extension install. We never search inside SQL; we pre-filter by time and service in SQL and compute cosine in NumPy. At scale this becomes a pgvector `vector(384)` column with an HNSW index (future scope).
- **Only masked text is stored:** if the database leaks, phone numbers and account numbers are not in it.

## Data volumes (hackathon)
About 30 knowledge items, about 200 seeded complaints, plus demo traffic. Everything fits in memory; indexes are there because the panel will ask, and because they are what would matter at scale.
