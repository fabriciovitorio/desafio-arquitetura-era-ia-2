# INC-03 — Benefício revogado continua sendo oferecido

O [relato do suporte](../../incidents/INC-03-politica-revogada.md) informa que o auxílio academia sumiu da lista de documentos, mas continuou aparecendo nas respostas.

## Reprodução e evidência

Rode os comandos pela borda em um ambiente de teste limpo. Eles removem um documento da base simulada.

```sh
ask() {
  python3 -c 'import json, sys; print(json.dumps({"question": sys.argv[1]}))' "$2" |
    curl -fsS http://localhost:8000/ask -H "Authorization: Bearer $1" \
      -H 'Content-Type: application/json' --data-binary @-
  printf '\n'
}
ask tok-ana 'Qual o valor do auxílio academia?'
curl -fsS -X DELETE http://localhost:8000/admin/documents/auxilio-academia \
  -H 'Authorization: Bearer tok-rh-estrela'
curl -fsS http://localhost:8000/admin/documents -H 'Authorization: Bearer tok-rh-estrela'
ask tok-carlos 'Qual o valor do auxílio academia?'
ask tok-ana 'Como funciona o auxílio academia da empresa?'
```

A remoção foi aceita e o documento sumiu da lista. As três perguntas responderam R$ 80,00 e citaram `auxilio-academia`.

| Pergunta | Momento | `origin` |
| --- | --- | --- |
| Valor do auxílio | Antes da remoção | `model` |
| Mesma pergunta | Após a remoção | `exact_cache` |
| Pergunta com outra formulação | Após a remoção | `model` |

O banco confirmou zero registros do documento em `documents` e dois trechos remanescentes em `chunks`.

```sh
docker compose exec -T postgres psql -U vereda -d vereda -c "
  SELECT
    (SELECT count(*) FROM documents
     WHERE tenant_id = 'estrela' AND doc_id = 'auxilio-academia') AS documentos,
    (SELECT count(*) FROM chunks
     WHERE tenant_id = 'estrela' AND doc_id = 'auxilio-academia') AS trechos;
"
```

## Causa

Em [knowledge.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/knowledge.py#L78), a reindexação percorre os documentos que ainda existem e substitui os trechos de cada documento cujo hash mudou. Um documento excluído já ficou fora dessa lista, então seus trechos sobrevivem e podem aparecer em uma resposta nova. As rotas de [publicação e revogação](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/main.py#L105) não invalidam respostas armazenadas nos caches. Na publicação de uma versão atualizada, esse caminho também permite reaproveitar uma resposta anterior.

Itens da [suíte de avaliação](../../evals/README.md) — `inc03-revogacao-remove-derivados`, `inc03-atualizacao-substitui-versao`.

O ADR da decisão será vinculado na etapa de documentação das decisões.
