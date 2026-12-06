-- Context DNA: per-user personalized memory system
-- Run in Supabase SQL Editor

-- 1. User profile (editable from personalization page)
CREATE TABLE IF NOT EXISTS user_context_dna (
    user_email          TEXT PRIMARY KEY,
    display_name        TEXT,
    role                TEXT,         -- e.g. "CSE final year student"
    goal                TEXT,         -- e.g. "become a senior AI developer"
    skill_level         TEXT,         -- beginner / intermediate / advanced
    tech_stack          TEXT,         -- e.g. "Python, React, SQL"
    resume_text         TEXT,         -- raw text extracted from uploaded resume
    personalization_on  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Activity events (written by every feature, read back for context injection)
CREATE TABLE IF NOT EXISTS context_dna_events (
    id          BIGSERIAL PRIMARY KEY,
    user_email  TEXT NOT NULL,
    feature     TEXT NOT NULL,      -- voidmain | circuit | secret_ai | global_chat | ignite | code_analyzer
    event_type  TEXT NOT NULL,      -- solved | asked | uploaded | generated | analyzed
    summary     TEXT,               -- short human-readable summary of the event
    metadata    JSONB DEFAULT '{}', -- feature-specific payload (topic, difficulty, etc.)
    embedding   VECTOR(384),        -- gte-small embedding for semantic retrieval
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS context_dna_events_user_idx
    ON context_dna_events (user_email, created_at DESC);

CREATE INDEX IF NOT EXISTS context_dna_events_feature_idx
    ON context_dna_events (user_email, feature, created_at DESC);

-- IVFFlat index for semantic retrieval (adjust lists= based on row count)
CREATE INDEX IF NOT EXISTS context_dna_events_emb_idx
    ON context_dna_events USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 50);
