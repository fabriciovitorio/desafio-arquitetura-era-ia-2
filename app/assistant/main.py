import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from opentelemetry.trace import SpanKind

from . import cache, config, db, document_safety, hr, knowledge, llm, retrieval, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)

_NO_SAFE_ANSWER = "Não encontrei essa informação nos documentos da sua empresa."


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question
    personal = hr.is_personal(question)

    with telemetry.operation("ask") as span:
        span.set_attribute("app.tenant_id", tenant_id)
        with telemetry.operation("cache.lookup") as cache_span:
            cache_span.set_attribute("app.cache.bypassed", personal)
            if not personal:
                cached = cache.get_exact(tenant_id, question)
                if cached is not None and document_safety.is_safe_response(cached):
                    span.set_attribute("app.origin", "exact_cache")
                    return {**cached, "origin": "exact_cache"}

            embedding = llm.embed([question])[0]
            if not personal:
                semantic = cache.get_semantic(tenant_id, embedding)
                if semantic is not None:
                    response, similarity = semantic
                    if document_safety.is_safe_response(response):
                        span.set_attribute("app.origin", "semantic_cache")
                        span.set_attribute("app.semantic_similarity", similarity)
                        return {**response, "origin": "semantic_cache"}

        employee = None
        if personal and x_employee_id:
            employee = hr.get_employee(tenant_id, x_employee_id)
        with telemetry.operation("retrieval.search") as retrieval_span:
            knowledge_version = None if personal else db.knowledge_version(tenant_id)
            chunks = retrieval.search(tenant_id, embedding)
            retrieval_span.set_attribute("app.retrieval.chunk_count", len(chunks))

        messages = build_messages(tenant_id, question, chunks, employee)
        with telemetry.operation(
            "chat",
            kind=SpanKind.CLIENT,
            attributes={
                "gen_ai.operation.name": "chat",
                "gen_ai.request.model": config.CHAT_MODEL,
            },
        ) as model_span:
            telemetry.record_messages(model_span, messages)
            text, usage = llm.chat(messages)
            telemetry.record_usage(model_span, usage)
        answer, cited = parse_model_output(text)
        answer_is_safe = document_safety.is_safe_text(answer)
        if not answer_is_safe:
            answer, cited = _NO_SAFE_ANSWER, []

        titles = {
            chunk["doc_id"]: document_safety.clean_text(chunk["title"]) or "Documento da empresa"
            for chunk in chunks
        }
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}

        if knowledge_version is not None and answer_is_safe:
            cache.store(tenant_id, knowledge_version, question, embedding, response)

        span.set_attribute("app.origin", "model")
        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    summary = knowledge.publish(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": summary}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    summary = knowledge.revoke(tenant_id, doc_id)
    if summary is None:
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": summary}
