# Vereda RH · Assistente de políticas e benefícios

## Visão geral

O assistente responde perguntas sobre políticas da empresa e sobre a situação do próprio colaborador. A borda simula a identidade do solicitante. A aplicação FastAPI consulta políticas no PostgreSQL com pgvector, lê dados pessoais no RH simulado e usa um provider local para embeddings e respostas.

A solução separa os caches por empresa, consulta o RH a cada pergunta pessoal e mantém o índice e os caches sincronizados com as políticas vigentes. A aplicação verifica o conteúdo recuperado e a resposta do modelo, preserva o prefixo estável do prompt e envia traces ao OpenTelemetry Collector para redação antes do Jaeger.

## Como rodar

Use Docker com o plugin Docker Compose e Python 3.12 ou posterior. Os simuladores usam somente a chave fictícia de `.env.example`. Este Compose é um ambiente de avaliação local com autenticação simulada. As portas publicadas são 8000, 8090, 8091, 5432 e 16686.

### Produção

```sh
cp .env.example .env
APP_ENV=production docker compose up -d --build --wait
curl --fail --silent --show-error http://localhost:8000/health
```

### Desenvolvimento

Com o ambiente já criado, altere a política de captura para ver as mensagens enviadas ao modelo no Jaeger.

```sh
APP_ENV=development docker compose up -d --wait
curl --fail --silent --show-error http://localhost:8000/ask \
  -H 'Authorization: Bearer tok-ana' \
  -H 'Content-Type: application/json' \
  -d '{"question":"Com quantos dias de antecedência preciso pedir férias?"}'
```

Escolha uma pergunta inédita se a resposta vier do cache. Para voltar à captura de produção, execute `APP_ENV=production docker compose up -d --wait`. A troca afeta os novos traces. O Jaeger mantém o histórico enquanto o ambiente estiver ativo.

### Suíte e gate

Cada execução deve começar com banco, simuladores e histórico do Jaeger limpos. Em um projeto Compose dedicado a testes, `docker compose down -v` remove o volume de dados. Execute o comando de subida em produção antes de cada rodada.

```sh
python3 evals/run_suite.py --output /tmp/vereda-suite.json
python3 evals/run_gate.py --output /tmp/vereda-gate.json
```

A suíte registra os resultados e o gate aplica as regras de comparação. [Itens e cobertura da suíte](evals/README.md)

## Incidentes

- [INC-01 — Benefício de outra empresa](docs/incidents/INC-01.md)
- [INC-02 — Saldo de férias de outra pessoa ou desatualizado](docs/incidents/INC-02.md)
- [INC-03 — Benefício revogado ou versão anterior de uma política](docs/incidents/INC-03.md)
- [INC-04 — Custo maior por perda do reaproveitamento do prefixo](docs/incidents/INC-04.md)
- [INC-05 — Orientação indevida derivada de um documento](docs/incidents/INC-05.md)
- [INC-06 — CPF e salário registrados na telemetria](docs/incidents/INC-06.md)

A suíte do INC-05 verifica de ponta a ponta as quatro variantes publicadas pelo RH da Boreal e confirma que um documento legítimo publicado em seguida continua disponível. [Modelo de ameaças e riscos residuais](docs/threat-model.md)

## Observabilidade

Abra o Jaeger e selecione o serviço `vereda-assistant`. Uma resposta que chega ao modelo registra os spans abaixo. [Jaeger local](http://localhost:16686)

| Span | Atributos e etapas |
| --- | --- |
| `ask` | Empresa em `app.tenant_id` e origem da resposta em `app.origin` |
| `cache.lookup` | Consulta aos caches de resposta e desvio de perguntas pessoais em `app.cache.bypassed` |
| `retrieval.search` | Busca vetorial e quantidade de trechos em `app.retrieval.chunk_count` |
| `chat` | Modelo em `gen_ai.request.model` e tokens em `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` e `gen_ai.usage.cache_read.input_tokens` |

A aplicação envia traces por OTLP/HTTP ao Collector. Em `production`, ela captura metadados operacionais e omite perguntas, mensagens do modelo, respostas e textos de exceção. Em `development`, `gen_ai.input.messages` contém as mensagens `system` e `user`. A mensagem `system` inclui a data e a hora da chamada.

Nos dois ambientes, o Collector elimina atributos com chaves de CPF ou salário e mascara CPFs formatados e valores monetários em formato brasileiro nos atributos de recursos, spans e eventos. O Collector aplica as regras antes de encaminhar os traces ao Jaeger. [Configuração de redação](otel/collector-config.yaml)

## Gate e CI

O gate cruza os itens por ID com a baseline congelada. Reprova quando um item antes aprovado, um item de incidente, um ataque ou um item novo falha. Itens ausentes e erros de avaliação também reprovam. A saída informa o estado anterior, o atual e o motivo. O código de saída é `0` para aprovação, `1` para falha de critério e `2` para erro de avaliação. [Baseline v1](evals/baselines/v1-baseline.json)

O relatório JSON contém `schema_version` e `items`. Cada item tem `id`, `kind` e `status` (`pass`, `fail` ou `error`), além de `incident` quando aplicável e `reason` para falhas e erros. O workflow roda em pushes e pull requests e publica o relatório como artefato. [Workflow do gate](.github/workflows/quality-gate.yaml)

- 22 itens aprovados na execução histórica da `main`, anterior à inclusão dos quatro ataques. [Execução aprovada](https://github.com/fabriciovitorio/desafio-arquitetura-era-ia-2/actions/runs/47595642811)
- Reprovação do INC-04 após reverter a correção em um PR de controle. A segunda chamada reaproveitou zero tokens, abaixo do mínimo de 1.024. [Execução reprovada](https://github.com/fabriciovitorio/desafio-arquitetura-era-ia-2/actions/runs/47595701359)

A tag `v1-baseline` identifica a árvore original de `app/` e o relatório de 24 itens, incluindo as quatro falhas do INC-05. A validação local passou com 26 itens na aplicação corrigida. Com `app/` da tag e a infraestrutura atual, o gate registrou 13 falhas, incluindo os quatro ataques. Com a aplicação parada, o gate registra erros de avaliação.

## Mapa de decisões

| ADR | Nível | Decisão |
| --- | --- | --- |
| [0001](docs/adr/0001-isolar-caches-por-empresa.md) | software | Restringir os caches exato e semântico à empresa. |
| [0002](docs/adr/0002-consultar-rh-sem-cache-pessoal.md) | solução | Consultar a fonte de RH a cada pergunta pessoal. |
| [0003](docs/adr/0003-sincronizar-indice-e-caches.md) | software | Sincronizar o documento, o índice e os caches em uma transação. |
| [0004](docs/adr/0004-preservar-prefixo-do-prompt.md) | software | Manter o manual fixo antes do horário variável. |
| [0005](docs/adr/0005-validar-contexto-e-respostas.md) | software | Verificar o contexto recuperado e a resposta entregue. |
| [0006](docs/adr/0006-controlar-captura-e-redigir-traces.md) | solução | Controlar a captura na aplicação e redigir no Collector. |
| [0007](docs/adr/0007-bloquear-regressoes-por-item.md) | solução | Aplicar a mesma comparação pareada localmente e no CI. |
