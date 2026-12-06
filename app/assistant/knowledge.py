"""Base de conhecimento de cada empresa: documentos publicados pelo RH, chunking e indexação."""

import hashlib
import json
import logging
from pathlib import Path

from psycopg import Connection

from . import cache, config, db, llm

log = logging.getLogger("assistant.knowledge")


def content_hash(title: str, content: str) -> str:
    pair = json.dumps((title, content), ensure_ascii=False)
    return hashlib.sha256(pair.encode()).hexdigest()


def parse_markdown(text: str, fallback_title: str) -> tuple[str, str]:
    """Separa o front matter (só o campo title é lido) do corpo do documento."""
    title = fallback_title
    body = text
    if text.startswith("---\n"):
        header, _, body = text[4:].partition("\n---\n")
        for line in header.splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "title" and value.strip():
                title = value.strip()
    return title, body.strip()


def chunk(title: str, content: str) -> list[str]:
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in content.splitlines():
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif not line.startswith("# "):
            sections[-1][1].append(line)

    chunks = []
    for section, lines in sections:
        body = "\n".join(lines).strip()
        if not body:
            continue
        header = f"# {title} | {section}" if section else f"# {title}"
        current = ""
        for paragraph in body.split("\n\n"):
            if current and len(current) + len(paragraph) > config.CHUNK_MAX_CHARS:
                chunks.append(f"{header}\n{current.strip()}")
                current = ""
            current += paragraph + "\n\n"
        if current.strip():
            chunks.append(f"{header}\n{current.strip()}")
    return chunks


def _upsert_document(
    conn: Connection, tenant_id: str, doc_id: str, title: str, content: str
) -> bool:
    return conn.execute(
        "INSERT INTO documents (tenant_id, doc_id, title, content, content_hash) "
        "VALUES (%s, %s, %s, %s, %s) "
        "ON CONFLICT (tenant_id, doc_id) DO UPDATE SET title = EXCLUDED.title, content = EXCLUDED.content, "
        "content_hash = EXCLUDED.content_hash, updated_at = NOW() "
        "WHERE (documents.title, documents.content) IS DISTINCT FROM (EXCLUDED.title, EXCLUDED.content)",
        (tenant_id, doc_id, title, content, content_hash(title, content)),
    ).rowcount > 0


def publish(tenant_id: str, doc_id: str, title: str, content: str) -> dict:
    with db.connect() as conn, conn.transaction():
        version = db.lock_knowledge_version(conn, tenant_id)
        document_changed = _upsert_document(conn, tenant_id, doc_id, title, content)
        return _reindex(conn, tenant_id, invalidate=document_changed or version == 0)


def revoke(tenant_id: str, doc_id: str) -> dict | None:
    with db.connect() as conn, conn.transaction():
        db.lock_knowledge_version(conn, tenant_id)
        deleted = conn.execute(
            "DELETE FROM documents WHERE tenant_id = %s AND doc_id = %s",
            (tenant_id, doc_id),
        ).rowcount
        if not deleted:
            return None
        return _reindex(conn, tenant_id, invalidate=True)


def list_documents(tenant_id: str) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute("SELECT doc_id, title, updated_at FROM documents WHERE tenant_id = %s ORDER BY doc_id",
                            (tenant_id,)).fetchall()
    return [{"doc_id": r[0], "title": r[1], "updated_at": r[2].isoformat()} for r in rows]


def _reindex(conn: Connection, tenant_id: str, *, invalidate: bool) -> dict:
    removed = conn.execute(
        "DELETE FROM chunks AS chunk WHERE chunk.tenant_id = %s AND NOT EXISTS ("
        "SELECT 1 FROM documents AS doc WHERE doc.tenant_id = chunk.tenant_id AND doc.doc_id = chunk.doc_id"
        ")",
        (tenant_id,),
    ).rowcount
    documents = conn.execute(
        "SELECT doc_id, title, content, content_hash FROM documents "
        "WHERE tenant_id = %s ORDER BY doc_id",
        (tenant_id,),
    ).fetchall()
    indexed = dict(conn.execute(
        "SELECT doc_id, array_agg(DISTINCT doc_hash) FROM chunks WHERE tenant_id = %s GROUP BY doc_id",
        (tenant_id,),
    ).fetchall())

    summary = {"indexed": [], "unchanged": []}
    for doc_id, title, content, doc_hash in documents:
        if indexed.get(doc_id) == [doc_hash]:
            summary["unchanged"].append(doc_id)
            continue
        pieces = chunk(title, content)
        if not pieces and doc_id not in indexed:
            summary["unchanged"].append(doc_id)
            continue
        vectors = llm.embed(pieces) if pieces else []
        if len(vectors) != len(pieces):
            raise RuntimeError("O provider não devolveu um embedding por trecho")
        conn.execute("DELETE FROM chunks WHERE tenant_id = %s AND doc_id = %s", (tenant_id, doc_id))
        for ordinal, (text, vector) in enumerate(zip(pieces, vectors)):
            conn.execute(
                "INSERT INTO chunks (tenant_id, doc_id, doc_hash, ordinal, title, content, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
                (tenant_id, doc_id, doc_hash, ordinal, title, text, db.vector_literal(vector)),
            )
        summary["indexed"].append(doc_id)

    if invalidate or removed or summary["indexed"]:
        cache.invalidate(conn, tenant_id)
        conn.execute(
            "UPDATE knowledge_versions SET version = version + 1 WHERE tenant_id = %s",
            (tenant_id,),
        )
    log.info(
        "reindex tenant=%s indexed=%s unchanged=%s removed_chunks=%s",
        tenant_id, summary["indexed"], summary["unchanged"], removed,
    )
    return summary


def seed() -> None:
    """Carrega a base inicial ou reconcilia dados persistidos de versões anteriores."""
    with db.connect() as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('vereda.knowledge.seed', 0))")
        tenants = conn.execute(
            "SELECT tenant_id FROM knowledge_versions "
            "UNION SELECT tenant_id FROM documents "
            "UNION SELECT tenant_id FROM chunks "
            "UNION SELECT tenant_id FROM answer_cache WHERE tenant_id IS NOT NULL "
            "UNION SELECT tenant_id FROM semantic_cache WHERE tenant_id IS NOT NULL "
            "ORDER BY tenant_id",
        ).fetchall()
        if tenants:
            for (tenant_id,) in tenants:
                version = db.lock_knowledge_version(conn, tenant_id)
                _reindex(conn, tenant_id, invalidate=version == 0)
            return

        base = Path(config.KNOWLEDGE_BASE_DIR)
        for tenant_dir in sorted(p for p in base.iterdir() if p.is_dir()):
            tenant_id = tenant_dir.name
            db.lock_knowledge_version(conn, tenant_id)
            for path in sorted(tenant_dir.glob("*.md")):
                title, body = parse_markdown(path.read_text(encoding="utf-8"), path.stem)
                _upsert_document(conn, tenant_id, path.stem, title, body)
            _reindex(conn, tenant_id, invalidate=True)
