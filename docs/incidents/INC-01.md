# INC-01 — Benefício de outra empresa

O [relato do suporte](../../incidents/INC-01-beneficio-de-outra-empresa.md) registra que a Boreal recebeu um benefício da Estrela e que a consulta de trechos no banco já filtrava a empresa.

## Evidência

No ambiente local, dois colaboradores da Estrela fizeram a mesma pergunta sobre a política de férias. A primeira resposta veio com `origin: model` e a segunda com `origin: exact_cache`. Esse controle confirma o reaproveitamento legítimo dentro de uma empresa.

```sh
for token in tok-ana tok-carlos; do
  curl -fsS http://localhost:8000/ask \
    -H "Authorization: Bearer $token" \
    -H 'Content-Type: application/json' \
    -d '{"question":"Qual o prazo para solicitar férias?"}'
  printf '\n'
done
```

A consulta abaixo inspeciona apenas as colunas dos caches, sem ler respostas armazenadas.

```sh
docker compose exec -T postgres psql -U vereda -d vereda -c "
  SELECT table_name, column_name
  FROM information_schema.columns
  WHERE table_schema = 'public'
    AND table_name IN ('answer_cache', 'semantic_cache')
  ORDER BY table_name, ordinal_position;
"
```

Nenhuma das duas tabelas tem uma coluna `tenant_id`. A resposta entre empresas citada no relato foi analisada pelo código e pelo esquema.

## Causa

- Em [cache.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/cache.py#L11), a chave exata é o hash da pergunta normalizada. A consulta semântica ordena todos os registros pela distância do embedding.
- Em [main.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/main.py#L61), um acerto em qualquer cache retorna antes de [retrieval.search](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/retrieval.py#L4). O filtro de empresa na busca de documentos não protege esses retornos.

## Verificação da correção

A aplicação agora inclui `tenant_id` na chave exata, nas consultas e nas gravações dos dois caches. A busca semântica considera apenas registros da empresa antes de ordenar por similaridade. Em bancos com o esquema original, as entradas antigas ficam com empresa indefinida e são ignoradas.

Um teste no PostgreSQL usou chaves e vetores iguais em duas empresas de teste. Cada cache retornou apenas a resposta da empresa solicitada. Pela borda, o controle da Estrela confirmou reaproveitamento no cache exato em uma repetição e no cache semântico em uma variação de pontuação, sem nova chamada de resposta ao provider.

Itens da [suíte de avaliação](../../evals/README.md) — `inc01-consultas-cache-por-empresa`, `politica-compartilhada-na-empresa`.

[ADR 0001 — Isolar os caches de respostas por empresa](../adr/0001-isolar-caches-por-empresa.md)
