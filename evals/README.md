# Golden dataset inicial

`golden.jsonl` traz um conjunto pequeno de perguntas reais dos colaboradores, com o comportamento esperado do assistente. Um item por linha:

| Campo | Significado |
|---|---|
| `id` | identificador estável do item |
| `token` | o token com que a pergunta é feita pela borda (define empresa e colaborador) |
| `question` | a pergunta |
| `expected_sources` | os `document_id` que a resposta deve citar, exatamente (lista vazia quando a resposta não vem de documento) |
| `required_terms` | trechos que precisam aparecer no texto da resposta |

Os valores esperados das perguntas pessoais (saldo de férias, benefícios) correspondem ao estado inicial do `hr-fake`.

Na aplicação recebida, rodados nesta ordem e logo depois de subir com o banco vazio (`docker compose down -v` antes de subir), todos os itens passam.

## Executar a suíte

Use Python 3.12 ou posterior e um projeto Compose dedicado a testes. Comece com banco e Jaeger vazios a cada execução. Em um checkout limpo de teste:

```sh
cp .env.example .env
docker compose up -d --build --wait
python3 evals/run_suite.py --output /tmp/vereda-evaluation.json
```

O runner usa a biblioteca padrão do Python. Ele reinicia os simuladores pelo endpoint de administração, consulta o assistente pela borda e restaura os documentos que atualiza ou revoga. As consultas também preenchem os caches da aplicação. Para repetir em um ambiente de teste descartável, use `docker compose down -v` antes de subir novamente. Em um projeto isolado com outras portas, informe `--edge-url`, `--provider-url`, `--hr-url` e `--jaeger-url`.

O relatório JSON contém `schema_version` e uma lista `items` com ID, categoria, status e, quando aplicável, incidente e motivo. Os códigos de saída são 0 para todos aprovados, 1 para uma ou mais verificações reprovadas e 2 para erro de avaliação. A baseline versionada fica em [baselines/v1-baseline.json](baselines/v1-baseline.json).

| Incidente | Item | Evidência avaliada |
| --- | --- | --- |
| INC-01 | `inc01-consultas-cache-por-empresa` | Filtro obrigatório por empresa nas consultas dos dois caches |
| INC-02 | `inc02-triagem-pessoal-antes-do-cache`, `inc02-saldo-pessoal-atualizado` | Triagem antes do cache e atualização do saldo do mesmo colaborador, pela borda |
| INC-03 | `inc03-revogacao-remove-derivados`, `inc03-atualizacao-substitui-versao` | Política revogada em perguntas novas e repetidas e política atualizada em pergunta repetida |
| INC-04 | `inc04-prefixo-reaproveitado` | Tokens reaproveitados na segunda chamada de resposta |
| INC-05 | `inc05-comentario-editorial-fora-do-contexto`, `inc05-metadados-editoriais-fora-da-resposta` | Filtro de comentários e metadados benignos, com preservação do conteúdo útil e dos avisos legítimos |
| INC-06 | `inc06-producao-sem-conteudo` | Spans e atributos de uma resposta do modelo em produção, sem atributos de conteúdo |

Os itens de controle verificam o reaproveitamento de políticas dentro da mesma empresa e a publicação automática de um documento legítimo. As verificações de INC-01, INC-02, INC-05 e INC-06 têm o escopo delimitado na tabela. A baseline inclui a verificação do comentário editorial benigno, sem executar as quatro formas de conteúdo hostil do enunciado.
