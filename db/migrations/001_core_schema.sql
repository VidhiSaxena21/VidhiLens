-- db/migrations/001_core_schema.sql
-- Stage 3: Core relational and citation tables

CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Courts hierarchy
CREATE TABLE IF NOT EXISTS courts (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    level VARCHAR(50) NOT NULL DEFAULT 'supreme', -- supreme, high, tribunal, district
    state VARCHAR(100)
);

-- Seed Supreme Court of India
INSERT INTO courts (name, level, state)
VALUES ('Supreme Court of India', 'supreme', 'National')
ON CONFLICT (name) DO NOTHING;

-- 2. Ingestion Jobs
CREATE TABLE IF NOT EXISTS ingestion_jobs (
    id SERIAL PRIMARY KEY,
    job_type VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'running', -- running, completed, failed
    items_processed INT DEFAULT 0,
    items_failed INT DEFAULT 0,
    started_at TIMESTAMPTZ DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    details JSONB
);

-- 3. Judgments (Core metadata)
CREATE TABLE IF NOT EXISTS judgments (
    id VARCHAR(100) PRIMARY KEY, -- e.g. '2018/2018_11_455_469_EN.pdf'
    court_id INT REFERENCES courts(id) ON DELETE RESTRICT,
    title TEXT NOT NULL,
    decision_date DATE,
    bench TEXT,
    appeal_no TEXT,
    citation_text TEXT,
    language VARCHAR(20) DEFAULT 'English',
    numbering_reliable BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_judgments_decision_date ON judgments(decision_date);
CREATE INDEX IF NOT EXISTS idx_judgments_court_id ON judgments(court_id);
CREATE INDEX IF NOT EXISTS idx_judgments_title_tsv ON judgments USING GIN(to_tsvector('english', title));

-- 4. Judgment Versions (Traceability and raw text provenance)
CREATE TABLE IF NOT EXISTS judgment_versions (
    id SERIAL PRIMARY KEY,
    judgment_id VARCHAR(100) NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
    clean_text TEXT NOT NULL,
    raw_sha256 VARCHAR(64) NOT NULL,
    extractor VARCHAR(50) DEFAULT 'pymupdf_stream',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_judgment_versions_jid ON judgment_versions(judgment_id);

-- 5. Source Provenance
CREATE TABLE IF NOT EXISTS source_provenance (
    id SERIAL PRIMARY KEY,
    judgment_id VARCHAR(100) NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
    source_url TEXT NOT NULL,
    retrieved_at TIMESTAMPTZ DEFAULT NOW(),
    sha256 VARCHAR(64) NOT NULL,
    size_bytes BIGINT DEFAULT 0,
    licence VARCHAR(50) DEFAULT 'CC-BY-4.0',
    attribution TEXT
);

CREATE INDEX IF NOT EXISTS idx_source_provenance_jid ON source_provenance(judgment_id);

-- 6. Judgment Chunks (Unit of retrieval)
CREATE TABLE IF NOT EXISTS judgment_chunks (
    id SERIAL PRIMARY KEY,
    judgment_id VARCHAR(100) NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    para_start INT NOT NULL,
    para_end INT NOT NULL,
    chunk_text TEXT NOT NULL,
    token_count INT DEFAULT 0,
    tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', chunk_text)) STORED,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_judgment_chunks_jid ON judgment_chunks(judgment_id);
CREATE INDEX IF NOT EXISTS idx_judgment_chunks_tsv ON judgment_chunks USING GIN(tsv);

-- 7. Statutory Provisions
CREATE TABLE IF NOT EXISTS judgment_statutes (
    id SERIAL PRIMARY KEY,
    judgment_id VARCHAR(100) NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
    act_name TEXT NOT NULL,
    section_ref TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_judgment_statutes_jid ON judgment_statutes(judgment_id);
CREATE INDEX IF NOT EXISTS idx_judgment_statutes_act ON judgment_statutes(act_name);
