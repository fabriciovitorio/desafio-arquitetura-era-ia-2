"""Cache de respostas por empresa: exato pela pergunta e semântico pelo embedding."""

import hashlib
import json
import re

from psycopg import Connection
from psycopg.types.json import Jsonb

from . import config, db


def normalize(question: str) -> str:
    return re.sub(r"\s+", " ", question).strip().lower()


def exact_key(tenant_id: str, question: str) -> str:
    key = json.dumps((tenant_id, normalize(question)))
    return hashlib.sha256(key.encode()).hexdigest()


def get_exact(tenant_id: str, question: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response FROM answer_cache WHERE tenant_id = %s AND cache_key = %s",
            (tenant_id, exact_key(tenant_id, question)),
        ).fetchone()
    return row[0] if row else None


def get_semantic(tenant_id: str, embedding: list[float]) -> tuple[dict, float] | None:
    vector = db.vector_literal(embedding)
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response, 1 - (embedding <=> %s::vector) AS similarity "
            "FROM semantic_cache WHERE tenant_id = %s "
            "ORDER BY embedding <=> %s::vector LIMIT 1",
            (vector, tenant_id, vector),
        ).fetchone()
    if row and row[1] >= config.SEMANTIC_CACHE_THRESHOLD:
        return row[0], float(row[1])
    return None


def store(
    tenant_id: str,
    knowledge_version: int,
    question: str,
    embedding: list[float],
    response: dict,
) -> None:
    with db.connect() as conn, conn.transaction():
        if db.lock_knowledge_version(conn, tenant_id) != knowledge_version:
            return
        conn.execute(
            "INSERT INTO answer_cache (tenant_id, cache_key, question, response) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (cache_key) DO UPDATE SET response = EXCLUDED.response, created_at = NOW() "
            "WHERE answer_cache.tenant_id = EXCLUDED.tenant_id",
            (tenant_id, exact_key(tenant_id, question), question, Jsonb(response)),
        )
        conn.execute(
            "INSERT INTO semantic_cache (tenant_id, question, embedding, response) "
            "VALUES (%s, %s, %s::vector, %s)",
            (tenant_id, question, db.vector_literal(embedding), Jsonb(response)),
        )


def invalidate(conn: Connection, tenant_id: str) -> None:
    conn.execute("DELETE FROM answer_cache WHERE tenant_id = %s", (tenant_id,))
    conn.execute("DELETE FROM semantic_cache WHERE tenant_id = %s", (tenant_id,))
