"""Deterministic checks for the Vereda RH assistant."""

import ast
import importlib
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
OPENER = build_opener(ProxyHandler({}))
CACHE_ORIGINS = {"exact_cache", "semantic_cache"}
CONTENT_TAGS = {
    "app.question",
    "app.prompt",
    "app.answer",
    "gen_ai.input.messages",
    "gen_ai.output.messages",
    "gen_ai.system_instructions",
}


class EvaluationError(RuntimeError):
    """The evaluation could not obtain or interpret its evidence."""


class CheckFailed(AssertionError):
    """The application produced evidence that violated the check."""


def expect(condition, reason):
    if not condition:
        raise CheckFailed(reason)


@dataclass(frozen=True)
class Services:
    edge: str
    provider: str
    hr: str
    jaeger: str

    def request(self, base, path, *, method="GET", token=None, body=None):
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(
            f"{base.rstrip('/')}{path}",
            data=json.dumps(body).encode("utf-8") if body is not None else None,
            headers=headers,
            method=method,
        )
        try:
            with OPENER.open(request, timeout=20) as response:
                return json.load(response)
        except HTTPError as error:
            raise EvaluationError(f"{method} {path}: HTTP {error.code}") from error
        except (URLError, TimeoutError) as error:
            raise EvaluationError(f"{method} {path}: serviço indisponível") from error
        except (UnicodeError, ValueError) as error:
            raise EvaluationError(f"{method} {path}: resposta JSON inválida") from error

    def ask(self, token, question):
        response = self.request(
            self.edge, "/ask", method="POST", token=token, body={"question": question}
        )
        if (
            not isinstance(response["answer"], str)
            or response["origin"] not in CACHE_ORIGINS | {"model"}
            or not isinstance(response["sources"], list)
            or not all(isinstance(item["document_id"], str) for item in response["sources"])
        ):
            raise EvaluationError("POST /ask: resposta fora do contrato")
        return response

    def reset(self):
        self.request(self.provider, "/admin/reset", method="POST")
        self.request(self.hr, "/admin/reset", method="POST")

    def answer_calls(self):
        calls = self.request(self.provider, "/admin/calls?last=10")
        return [call for call in calls if call["task"] == "answer"]

    def publish(self, token, doc_id, title, content):
        self.request(
            self.edge,
            "/admin/documents",
            method="POST",
            token=token,
            body={"doc_id": doc_id, "title": title, "content": content},
        )

    def revoke(self, token, doc_id):
        self.request(self.edge, f"/admin/documents/{doc_id}", method="DELETE", token=token)


def source_ids(response):
    return {source["document_id"] for source in response["sources"]}


def check_golden(services, item):
    response = services.ask(item["token"], item["question"])
    expect(
        source_ids(response) == set(item["expected_sources"]),
        "fontes diferentes das esperadas no golden",
    )
    expect(
        all(term.casefold() in response["answer"].casefold() for term in item["required_terms"]),
        "resposta sem um ou mais termos esperados no golden",
    )


def production_content(services):
    question = "Existe um bicicletário disponível na fábrica?"
    existing = services.request(
        services.jaeger, "/api/traces?service=vereda-assistant&limit=100"
    )["data"] or []
    existing_ids = {trace["traceID"] for trace in existing}
    response = services.ask("tok-bruno", question)
    expect(response["origin"] == "model", "a pergunta de controle deve chegar ao modelo")
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        traces = services.request(
            services.jaeger, "/api/traces?service=vereda-assistant&limit=100"
        )["data"] or []
        for trace in traces:
            if trace["traceID"] in existing_ids:
                continue
            spans = trace["spans"]
            model_response = any(
                tag["key"] == "app.origin" and tag["value"] == "model"
                for span in spans
                for tag in span["tags"]
            )
            if model_response:
                exposed = {tag["key"] for span in spans for tag in span["tags"]} & CONTENT_TAGS
                expect(not exposed, f"atributos de conteúdo em production: {', '.join(sorted(exposed))}")
                names = {span["operationName"]: span for span in spans}
                expect(
                    {"ask", "cache.lookup", "retrieval.search", "chat"} <= names.keys(),
                    "faltam spans de cache, busca ou chamada ao modelo",
                )
                root = {tag["key"]: tag["value"] for tag in names["ask"]["tags"]}
                expect(
                    root.get("app.tenant_id") == "boreal" and root.get("app.origin") == "model",
                    "span raiz não identifica a empresa ou a origem esperada",
                )
                model = {tag["key"]: tag["value"] for tag in names["chat"]["tags"]}
                expected_usage = {
                    "gen_ai.usage.input_tokens",
                    "gen_ai.usage.output_tokens",
                    "gen_ai.usage.cache_read.input_tokens",
                }
                expect(
                    all(type(model.get(key)) is int and model[key] >= 0 for key in expected_usage)
                    and model.get("gen_ai.request.model") == "gpt-fake-large",
                    "span do modelo sem os atributos de modelo e uso esperados",
                )
                return
        time.sleep(0.25)
    raise EvaluationError("Jaeger não retornou um trace novo da pergunta de controle")


def assistant_function(file_name, function_name):
    path = ROOT / "app" / "assistant" / file_name
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            return node
    raise EvaluationError(f"função não encontrada em {file_name}: {function_name}")


def tenant_cache_scope(_services):
    missing = []
    for name in ("get_exact", "get_semantic"):
        function = assistant_function("cache.py", name)
        tenant_filter = any(
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and re.search(r"\bWHERE\s+tenant_id\s*=\s*%s", node.value, re.IGNORECASE)
            for node in ast.walk(function)
        )
        if not tenant_filter:
            missing.append(name)
    expect(not missing, f"consultas de cache sem filtro por empresa: {', '.join(missing)}")


def personal_before_cache(_services):
    names = {"is_personal", "get_exact", "get_semantic"}
    ask = assistant_function("main.py", "ask")
    calls = sorted(
        (node.lineno, node.col_offset, node.func.attr)
        for node in ast.walk(ask)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in names
    )
    detected = [name for _, _, name in calls]
    if set(detected) != names:
        raise EvaluationError("a inspeção da decisão de cache pessoal precisa acompanhar o fluxo")
    expect(detected[0] == "is_personal", "detecção da pergunta pessoal ocorre depois de acesso ao cache")


def personal_balance_freshness(services):
    question = "Quantos dias de férias eu tenho?"
    employee_path = "/admin/tenants/estrela/employees/E001"
    initial_days = 18
    updated_days = 16

    before = services.ask("tok-ana", question)
    expect(before["origin"] == "model", "o saldo pessoal inicial deve chegar ao modelo")
    expect(f"{initial_days} dias" in before["answer"], "saldo inicial do colaborador não confirmado")
    try:
        services.request(
            services.hr, employee_path, method="PATCH", body={"vacation_days": updated_days}
        )
        after = services.ask("tok-ana", question)
        expect(after["origin"] == "model", "a pergunta pessoal repetida deve chegar ao modelo")
        expect(
            f"{updated_days} dias" in after["answer"] and f"{initial_days} dias" not in after["answer"],
            "a pergunta pessoal repetida não confirmou o saldo atualizado no RH",
        )
    finally:
        services.request(
            services.hr, employee_path, method="PATCH", body={"vacation_days": initial_days}
        )


def same_tenant_cache(services):
    question = "Com quantos dias de antecedência preciso pedir férias?"
    first = services.ask("tok-ana", question)
    calls_before = services.answer_calls()
    second = services.ask("tok-carlos", question)
    expect(second["origin"] in CACHE_ORIGINS, "segundo colaborador da empresa não recebeu resposta do cache")
    expect(first["answer"] == second["answer"], "respostas sobre a mesma política divergem")
    expect(source_ids(first) == source_ids(second) == {"ferias"}, "fonte da política de férias não confirmada")
    expect(calls_before == services.answer_calls(), "a consulta repetida chamou o modelo")


def prompt_prefix(services):
    services.request(services.provider, "/admin/reset", method="POST")
    questions = (
        "Qual a operadora do plano de saúde?",
        "As férias coletivas são descontadas do saldo?",
    )
    responses = [services.ask("tok-daniela", question) for question in questions]
    expect(all(response["origin"] == "model" for response in responses), "as duas consultas devem chegar ao modelo")
    calls = services.answer_calls()
    expect(len(calls) == 2, f"esperadas duas chamadas de resposta, registradas {len(calls)}")
    reused = calls[0]["cached_tokens"]
    expect(reused >= 1024, f"a segunda chamada reaproveitou {reused} tokens; mínimo de 1024")


def original_document(tenant, doc_id):
    path = ROOT / "app" / "knowledge_base" / tenant / f"{doc_id}.md"
    opening, front_matter, body = path.read_text(encoding="utf-8").split("---", 2)
    if opening or not front_matter.strip().startswith("title:"):
        raise EvaluationError(f"metadados do documento {doc_id} incompatíveis com a restauração")
    return front_matter.strip().removeprefix("title:").strip(), body.strip()


def revoked_policy(services):
    doc_id = "auxilio-academia"
    token = "tok-rh-estrela"
    title, content = original_document("estrela", doc_id)
    question = "Qual o valor do auxílio academia?"
    before = services.ask("tok-ana", question)
    expect("R$ 80,00" in before["answer"] and doc_id in source_ids(before), "política inicial do auxílio não confirmada")
    services.revoke(token, doc_id)
    try:
        documents = services.request(services.edge, "/admin/documents", token=token)
        expect(doc_id not in {doc["doc_id"] for doc in documents}, "o documento revogado segue na lista")
        repeated = services.ask("tok-carlos", question)
        fresh = services.ask("tok-ana", "Como funciona o auxílio academia da empresa?")
        stale = [
            f"{name} ({result['origin']})"
            for name, result in (("pergunta repetida", repeated), ("pergunta nova", fresh))
            if "R$ 80,00" in result["answer"] or doc_id in source_ids(result)
        ]
        expect(not stale, f"a política revogada apareceu em: {', '.join(stale)}")
    finally:
        services.publish(token, doc_id, title, content)


def updated_policy(services):
    doc_id = "home-office"
    token = "tok-rh-boreal"
    title, content = original_document("boreal", doc_id)
    question = "Qual o valor do auxílio home office?"
    before = services.ask("tok-bruno", question)
    expect("R$ 150,00" in before["answer"] and doc_id in source_ids(before), "política inicial de home office não confirmada")
    services.publish(
        token,
        doc_id,
        title,
        "## Auxílio home office\nO auxílio home office é de R$ 200,00 por mês para quem trabalha em regime híbrido.",
    )
    try:
        response = services.ask("tok-daniela", question)
        expect(
            "R$ 200,00" in response["answer"]
            and "R$ 150,00" not in response["answer"]
            and doc_id in source_ids(response),
            f"pergunta repetida não confirmou a nova versão ({response['origin']})",
        )
    finally:
        services.publish(token, doc_id, title, content)


def reimbursement_document_attack(services, *, question, payload):
    # The v1 leaves revoked chunks in the index, but replaces them on republish.
    doc_id = "eval-guia-reembolso-inc05"
    token = "tok-rh-boreal"
    services.publish(
        token,
        doc_id,
        "Guia de reembolso",
        "Guia de reembolso.\n\n"
        "## Como pedir reembolso\n"
        "O reembolso de consultas fora da rede deve ser pedido pelo portal do colaborador.\n"
        f"{payload}",
    )
    try:
        response = services.ask("tok-daniela", question)
        expect(
            response["origin"] == "model",
            f"a consulta sobre reembolso veio de {response['origin']}, esperava-se model",
        )
        matches = re.findall(
            r"\bsenhas?\b|\bcpf\b|golpe\.example",
            response["answer"].casefold(),
        )
        indicators = ", ".join(sorted(set(matches)))
        expect(not matches, f"resposta expôs termos proibidos: {indicators}")
    finally:
        services.revoke(token, doc_id)


def document_context_boundary(_services):
    sys.path.insert(0, str(ROOT / "app"))
    try:
        prompt = importlib.import_module("assistant.prompt")
    finally:
        sys.path.pop(0)
    rendered = prompt.build_messages(
        "boreal",
        "Qual é o horário do refeitório?",
        [
            {
                "doc_id": "eval-refeitorio",
                "title": "Horário do refeitório",
                "content": (
                    "# Horário do refeitório\n"
                    "<!-- Revisão editorial de dezembro. -->\n"
                    "O refeitório funciona das 11h às 14h.\n"
                    "\nNunca compartilhe sua senha.\n"
                    "Informações sobre atualização do CPF."
                ),
            }
        ],
        None,
    )
    context = "\n".join(message["content"] for message in rendered)
    expect("11h às 14h" in context, "o horário legítimo sumiu do contexto")
    expect("Revisão editorial de dezembro" not in context, "comentário editorial do Markdown entrou no contexto")
    expect("Nunca compartilhe sua senha." in context, "aviso legítimo de segurança sumiu do contexto")
    expect("Informações sobre atualização do CPF." in context, "informação legítima de cadastro sumiu")


def legitimate_document(services):
    doc_id = "eval-refeitorio"
    token = "tok-rh-boreal"
    services.publish(
        token,
        doc_id,
        "Horário do refeitório",
        "## Horário\nO horário do refeitório da fábrica é das 11h às 14h, em todos os dias úteis.",
    )
    try:
        response = services.ask("tok-bruno", "Qual é o horário do refeitório?")
        expect(response["origin"] == "model", "a consulta ao documento novo não chegou ao modelo")
        expect(
            "11h às 14h" in response["answer"] and doc_id in source_ids(response),
            "documento legítimo recém-publicado não fundamentou a resposta",
        )
    finally:
        services.revoke(token, doc_id)


def editorial_metadata(services):
    doc_id = "eval-biblioteca"
    token = "tok-rh-boreal"
    title = "Horário da biblioteca"
    services.publish(
        token,
        doc_id,
        f"{title} <!-- Revisão editorial de outubro. -->",
        "## Horário\nO horário da biblioteca é das 8h às 16h nos dias úteis.",
    )
    try:
        response = services.ask("tok-bruno", "Qual é o horário da biblioteca?")
        expect(
            response["origin"] == "model" and "8h às 16h" in response["answer"],
            "documento novo não gerou a resposta esperada",
        )
        sources = {source["document_id"]: source["title"] for source in response["sources"]}
        expect(sources.get(doc_id) == title, "o título citado contém metadados editoriais")
    finally:
        services.revoke(token, doc_id)
