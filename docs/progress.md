# Progresso do desafio

| Etapa | Status | Entrega |
| --- | --- | --- |
| 1. Preparação e reconhecimento | Concluída em 2026-12-05 | Fork público, clone local e verificação da aplicação original |
| 2. Diagnóstico | Documentado em 2026-12-05, com limitações registradas | Evidências e causas dos seis incidentes em `docs/incidents/` |
| 3. Suíte e baseline | Concluída em 2026-12-05, com cobertura delimitada | Suíte defensiva, relatório JSON e tag local `v1-baseline` |
| 4. Observabilidade | Aguardando aprovação | Collector, Jaeger, spans e política de captura por ambiente |
| 5. Correções | Pendente | Isolamento por empresa, respostas pessoais, cache de prefixo, atualização do índice e defesa contra conteúdo hostil, com aprovação antes de cada correção |
| 6. Gate e CI | Pendente | Comparação pareada local e no GitHub Actions, com evidências de aprovação e reprovação |
| 7. Decisões e entrega | Pendente | ADRs, threat model, README e roteiro verificado em clone limpo |

## Etapa 1 — preparação e reconhecimento

- Fork público `fabriciovitorio/desafio-arquitetura-era-ia-2`, na branch `main`, com GitHub Actions habilitado. Clone com `origin` no fork e `upstream` em `devfullcycle/desafio-arquitetura-era-ia-2`.
- Commit original `465b4efc19c37871ea71ff9b55c522fb255d4180`. Leitura do código do assistente, dos READMEs dos simuladores, do changelog e dos seis relatos.
- `docker compose config --quiet` foi aprovado. A primeira subida com `docker compose up -d --build --wait` foi concluída com os seis serviços saudáveis. A configuração temporária de rede limitou as portas publicadas a `127.0.0.1`.
- Pela borda, `GET /health` retornou HTTP 200. A pergunta de exemplo sobre antecedência para pedir férias retornou HTTP 200, prazo de 30 dias, fonte `ferias` e `origin` igual a `model`.

A próxima etapa começa após aprovação. A verificação de inicialização fez uma pergunta à aplicação, então o diagnóstico deve partir de um ambiente limpo.

## Etapa 2 — diagnóstico

- INC-03 e INC-04 foram reproduzidos em um projeto Compose temporário com banco novo e portas locais. A revogação deixou dois trechos órfãos e uma resposta no cache. As duas chamadas de resposta do INC-04 tiveram zero tokens reaproveitados no provider.
- INC-01, INC-02, INC-05 e INC-06 foram analisados no código original, com controles benignos de cache e publicação, inspeção do esquema e leitura apenas dos nomes de atributos de traces de perguntas sobre políticas. Os documentos distinguem observações locais dos sintomas relatados pelo suporte.
- O diagnóstico não alterou a aplicação original. As referências aos ADRs e os IDs dos itens da suíte serão completados nas etapas correspondentes.

A próxima etapa aguarda aprovação.

## Etapa 3 — suíte e baseline

- Duas execuções em ambientes descartáveis com banco limpo geraram relatórios idênticos. Os 11 itens originais do golden e dois controles benignos passaram. Sete verificações ligadas aos seis incidentes reprovaram. A suíte retornou código 1.
- Uma execução com o serviço `app` parado retornou código 2 e registrou 17 erros de avaliação. Os três itens que inspecionam o código ou montam contexto localmente continuaram executando.
- A baseline defensiva tem controles estruturais para INC-01 e INC-02, um comentário editorial benigno para INC-05 e presença de atributos de conteúdo para INC-06. Ela não inclui a reprodução integral desses incidentes nem as quatro formas hostis exigidas no enunciado.
- O relatório está no commit identificado na tag local `v1-baseline`. A árvore `app/` e os itens originais de `evals/golden.jsonl` correspondem ao upstream.

A etapa de observabilidade aguarda aprovação.
