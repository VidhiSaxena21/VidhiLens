-- db/migrations/002_embeddings.sql
-- Stage 4: Embeddings schema and pgvector HNSW indexing

CREATE TABLE IF NOT EXISTS embedding_models (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    dimension INT NOT NULL,
    query_prefix TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Seed BAAI/bge-small-en-v1.5
INSERT INTO embedding_models (name, dimension, query_prefix)
VALUES ('BAAI/bge-small-en-v1.5', 384, 'Represent this sentence for searching relevant passages: ')
ON CONFLICT (name) DO NOTHING;

-- Chunk Embeddings (vector column dimension 384 for bge-small)
CREATE TABLE IF NOT EXISTS chunk_embeddings (
    id SERIAL PRIMARY KEY,
    chunk_id INT NOT NULL REFERENCES judgment_chunks(id) ON DELETE CASCADE,
    model_id INT NOT NULL REFERENCES embedding_models(id) ON DELETE RESTRICT,
    embedding vector(384) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (chunk_id, model_id)
);

CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_cid ON chunk_embeddings(chunk_id);
CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_mid ON chunk_embeddings(model_id);

-- HNSW Vector Index for fast cosine similarity search
CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_hnsw
    ON chunk_embeddings USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
