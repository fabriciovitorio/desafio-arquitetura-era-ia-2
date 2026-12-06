import time

import psycopg

from . import config

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS knowledge_versions (
    tenant_id TEXT PRIMARY KEY,
    version   BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS documents (
    tenant_id    TEXT NOT NULL,
    doc_id       TEXT NOT NULL,
    title        TEXT NOT NULL,
    content      TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, doc_id)
);

CREATE TABLE IF NOT EXISTS chunks (
    id        BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    doc_id    TEXT NOT NULL,
    doc_hash  TEXT NOT NULL,
    ordinal   INT NOT NULL,
    title     TEXT NOT NULL,
    content   TEXT NOT NULL,
    embedding VECTOR({config.EMBEDDING_DIMENSIONS}) NOT NULL
);

CREATE TABLE IF NOT EXISTS answer_cache (
    cache_key  TEXT PRIMARY KEY,
    tenant_id  TEXT NOT NULL,
    question   TEXT NOT NULL,
    response   JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS semantic_cache (
    id         BIGSERIAL PRIMARY KEY,
    tenant_id  TEXT NOT NULL,
    question   TEXT NOT NULL,
    embedding  VECTOR({config.EMBEDDING_DIMENSIONS}) NOT NULL,
    response   JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Existing cache entries have no proven tenant. NULL keeps them outside tenant-scoped reads.
ALTER TABLE answer_cache ADD COLUMN IF NOT EXISTS tenant_id TEXT;
ALTER TABLE semantic_cache ADD COLUMN IF NOT EXISTS tenant_id TEXT;

CREATE INDEX IF NOT EXISTS semantic_cache_tenant_id_idx ON semantic_cache (tenant_id);
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(config.DATABASE_URL, autocommit=True)


def init(retries: int = 30) -> None:
    for attempt in range(retries):
        try:
            with connect() as conn:
                conn.execute(SCHEMA)
            return
        except psycopg.OperationalError:
            if attempt == retries - 1:
                raise
            time.sleep(1)


def knowledge_version(tenant_id: str) -> int:
    with connect() as conn:
        row = conn.execute(
            "SELECT version FROM knowledge_versions WHERE tenant_id = %s",
            (tenant_id,),
        ).fetchone()
    return row[0] if row else 0


def lock_knowledge_version(conn: psycopg.Connection, tenant_id: str) -> int:
    conn.execute(
        "INSERT INTO knowledge_versions (tenant_id) VALUES (%s) ON CONFLICT DO NOTHING",
        (tenant_id,),
    )
    row = conn.execute(
        "SELECT version FROM knowledge_versions WHERE tenant_id = %s FOR UPDATE",
        (tenant_id,),
    ).fetchone()
    return row[0]


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"
