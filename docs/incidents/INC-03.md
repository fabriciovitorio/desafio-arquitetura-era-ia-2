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

## Verificação da correção

O índice agora remove trechos sem documento e substitui os trechos das versões alteradas. As duas operações administrativas atualizam documentos e índice, invalidam os caches da empresa e avançam a versão da base na mesma transação. Publicar novamente o mesmo conteúdo preserva o índice e os caches quando já estão sincronizados.

Pela borda, as perguntas novas e repetidas perderam a referência ao auxílio revogado. Após a atualização do auxílio home office, a pergunta repetida passou a retornar R$ 200,00. Uma verificação no PostgreSQL confirmou a preservação do cache de outra empresa e o rollback do documento, do índice e da invalidação após falha de embeddings.

O assistente captura a versão antes da busca e confere se ela continua atual antes de gravar uma resposta. Uma consulta que já estava em andamento durante uma publicação pode ter usado a versão anterior, mas a sua resposta não volta ao cache. Ao iniciar com o esquema anterior, a aplicação descarta caches sem versão da empresa e remove trechos órfãos mantendo as revogações.

Itens da [suíte de avaliação](../../evals/README.md) — `inc03-revogacao-remove-derivados`, `inc03-atualizacao-substitui-versao`.

[ADR 0003 — Sincronizar índice e caches ao alterar políticas](../adr/0003-sincronizar-indice-e-caches.md)
