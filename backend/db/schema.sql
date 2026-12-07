-- Owner: M2 (Data). PostgreSQL 15. Idempotent: safe to run many times. Design: docs/01-design/DATA_MODEL.md
CREATE TABLE IF NOT EXISTS agents (
    id            UUID PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('agent', 'supervisor')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS incidents (
    id              UUID PRIMARY KEY,
    category        TEXT NOT NULL,
    service         TEXT NOT NULL,
    location_norm   TEXT,
    status          TEXT NOT NULL CHECK (status IN ('suspected', 'confirmed', 'resolved')),
    complaint_count INT  NOT NULL CHECK (complaint_count >= 1),
    first_seen_at   TIMESTAMPTZ NOT NULL,
    last_seen_at    TIMESTAMPTZ NOT NULL,
    bulletin_id     TEXT
);
CREATE INDEX IF NOT EXISTS idx_incidents_open ON incidents (service, location_norm, last_seen_at) WHERE status <> 'resolved';

CREATE TABLE IF NOT EXISTS complaints (
    id            UUID PRIMARY KEY,
    customer_ref  TEXT CHECK (customer_ref IS NULL OR customer_ref ~ '^CUST-[0-9]{4,10}$'),
    channel       TEXT NOT NULL CHECK (channel IN ('app', 'web', 'email', 'chat', 'call_note')),
    service       TEXT NOT NULL DEFAULT 'other',
    location_raw  TEXT,
    location_norm TEXT,
    reported_at   TIMESTAMPTZ NOT NULL,
    received_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    text_masked   TEXT NOT NULL CHECK (char_length(text_masked) BETWEEN 1 AND 2000),
    text_hash     CHAR(64) NOT NULL,
    embedding     REAL[],
    status        TEXT NOT NULL CHECK (status IN ('triaged', 'needs_human', 'decided')),
    incident_id   UUID REFERENCES incidents (id),
    duplicate_of  UUID REFERENCES complaints (id),
    version       INT  NOT NULL DEFAULT 1,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_complaints_customer_hash ON complaints (customer_ref, text_hash);
CREATE INDEX IF NOT EXISTS idx_complaints_service_time  ON complaints (service, received_at DESC);
CREATE INDEX IF NOT EXISTS idx_complaints_status_time   ON complaints (status, received_at DESC);
CREATE INDEX IF NOT EXISTS idx_complaints_incident      ON complaints (incident_id);

CREATE TABLE IF NOT EXISTS triage_results (
    complaint_id         UUID PRIMARY KEY REFERENCES complaints (id),
    category             TEXT NOT NULL CHECK (category IN ('Network', 'Billing', 'Recharge', 'Activation', 'Other')),
    category_confidence  REAL NOT NULL,
    category_margin      REAL NOT NULL,
    category_scores      JSONB NOT NULL,
    intent               TEXT NOT NULL,
    urgency              TEXT NOT NULL CHECK (urgency IN ('low', 'medium', 'high')),
    urgency_reasons      TEXT[] NOT NULL DEFAULT '{}',
    top_terms            TEXT[] NOT NULL DEFAULT '{}',
    needs_human          BOOLEAN NOT NULL,
    fallback_reasons     TEXT[] NOT NULL DEFAULT '{}',
    action_code          TEXT NOT NULL,
    action_text          TEXT NOT NULL,
    action_evidence_ids  TEXT[] NOT NULL DEFAULT '{}',
    model_version        TEXT NOT NULL,
    processing_ms        INT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_triage_cat_urgency ON triage_results (category, urgency);

CREATE TABLE IF NOT EXISTS complaint_links (
    complaint_id         UUID NOT NULL REFERENCES complaints (id),
    related_complaint_id UUID NOT NULL REFERENCES complaints (id),
    link_type            TEXT NOT NULL CHECK (link_type IN ('exact_duplicate', 'semantic_duplicate', 'related_incident')),
    similarity           REAL NOT NULL,
    reason               TEXT NOT NULL,
    PRIMARY KEY (complaint_id, related_complaint_id),
    CHECK (complaint_id <> related_complaint_id)
);

CREATE TABLE IF NOT EXISTS knowledge_items (
    id            TEXT PRIMARY KEY,
    type          TEXT NOT NULL CHECK (type IN ('faq', 'outage_bulletin', 'resolved_complaint')),
    title         TEXT NOT NULL,
    body          TEXT NOT NULL,
    category      TEXT,
    service       TEXT,
    location_norm TEXT,
    valid_from    TIMESTAMPTZ,
    valid_to      TIMESTAMPTZ,
    approved      BOOLEAN NOT NULL DEFAULT TRUE,
    embedding     REAL[]
);
CREATE INDEX IF NOT EXISTS idx_knowledge_type_cat ON knowledge_items (type, category);

CREATE TABLE IF NOT EXISTS case_evidence (
    complaint_id UUID NOT NULL REFERENCES complaints (id),
    knowledge_id TEXT NOT NULL REFERENCES knowledge_items (id),
    rank         INT  NOT NULL,
    score        REAL NOT NULL,
    PRIMARY KEY (complaint_id, knowledge_id)
);

CREATE TABLE IF NOT EXISTS drafts (
    id                   UUID PRIMARY KEY,
    complaint_id         UUID NOT NULL REFERENCES complaints (id),
    provider             TEXT NOT NULL,
    prompt_version       TEXT NOT NULL,
    text                 TEXT NOT NULL,
    guardrail_passed     BOOLEAN NOT NULL,
    guardrail_violations JSONB NOT NULL DEFAULT '[]',
    created_at           TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_drafts_complaint ON drafts (complaint_id, created_at);

CREATE TABLE IF NOT EXISTS decisions (
    id             UUID PRIMARY KEY,
    complaint_id   UUID NOT NULL UNIQUE REFERENCES complaints (id),
    agent_id       UUID NOT NULL REFERENCES agents (id),
    action         TEXT NOT NULL,
    final_text     TEXT,
    edited         BOOLEAN NOT NULL,
    edit_distance  INT NOT NULL,
    triage_seconds INT NOT NULL,
    decided_at     TIMESTAMPTZ NOT NULL,
    note           TEXT
);
CREATE INDEX IF NOT EXISTS idx_decisions_time ON decisions (decided_at);

CREATE TABLE IF NOT EXISTS audit_events (
    id           BIGSERIAL PRIMARY KEY,
    complaint_id UUID NOT NULL REFERENCES complaints (id),
    actor        TEXT NOT NULL,
    event_type   TEXT NOT NULL,
    payload      JSONB NOT NULL DEFAULT '{}',
    created_at   TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_complaint ON audit_events (complaint_id, created_at);
