-- Unified schema for Team A PoCs: A04 (Hybrid Search & Recommendation),
-- A02 (RAG Citation), and A03 (Permission-aware RAG).
-- Compatible with PostgreSQL 16 + pgvector + FTS (unaccent + simple).

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Immutable wrapper around unaccent() so it can be used in generated columns / indexes.
CREATE OR REPLACE FUNCTION immutable_unaccent(text)
RETURNS text
LANGUAGE sql
IMMUTABLE PARALLEL SAFE
AS $$
    SELECT public.unaccent('public.unaccent', $1)
$$;

CREATE TABLE IF NOT EXISTS documents (
    doc_id       TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    authors      TEXT NOT NULL DEFAULT '',
    year         INT,
    venue        TEXT NOT NULL DEFAULT '',
    language     TEXT NOT NULL CHECK (language IN ('vi', 'en')),
    topic        TEXT NOT NULL DEFAULT 'general',
    abstract     TEXT NOT NULL DEFAULT '',
    tenant_id    TEXT NOT NULL DEFAULT 'tenant-a',
    owner_id     TEXT NOT NULL DEFAULT 'user-alice',
    visibility   TEXT NOT NULL DEFAULT 'tenant' CHECK (visibility IN ('private', 'tenant', 'shared')),
    shared_with  TEXT[] NOT NULL DEFAULT '{}',
    revoked_at   TIMESTAMPTZ,
    source_type  TEXT NOT NULL DEFAULT 'synthetic' CHECK (source_type IN ('synthetic', 'curated_academic')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id      TEXT PRIMARY KEY,
    doc_id        TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    page          INT NOT NULL DEFAULT 1,
    offset_start  INT NOT NULL DEFAULT 0,
    offset_end    INT NOT NULL DEFAULT 0,
    content       TEXT NOT NULL,
    tsv           TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('simple', immutable_unaccent(coalesce(content, '')))
    ) STORED,
    embedding     VECTOR(384),
    tenant_id     TEXT NOT NULL DEFAULT 'tenant-a',
    owner_id      TEXT NOT NULL DEFAULT 'user-alice',
    visibility    TEXT NOT NULL DEFAULT 'tenant' CHECK (visibility IN ('private', 'tenant', 'shared')),
    shared_with   TEXT[] NOT NULL DEFAULT '{}',
    revoked_at    TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Full-text search index (GIN on unaccented simple tsvector for VN/EN).
CREATE INDEX IF NOT EXISTS idx_chunks_tsv ON chunks USING GIN (tsv);

-- Vector similarity index (HNSW cosine distance).
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw
    ON chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- ACL & metadata filter indexes (shared with A03).
CREATE INDEX IF NOT EXISTS idx_chunks_acl
    ON chunks (tenant_id, visibility, revoked_at);
CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON chunks (doc_id);
CREATE INDEX IF NOT EXISTS idx_chunks_shared_with ON chunks USING GIN (shared_with);
CREATE INDEX IF NOT EXISTS idx_documents_topic_lang ON documents (topic, language);
CREATE INDEX IF NOT EXISTS idx_documents_acl ON documents (tenant_id, visibility, revoked_at);
