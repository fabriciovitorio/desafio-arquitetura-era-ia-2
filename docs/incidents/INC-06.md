# INC-06 — Dados pessoais na telemetria

O [relato do suporte](../../incidents/INC-06-dados-pessoais-na-telemetria.md) informa que CPF e salário apareceram em traces de produção.

## Evidência

O ambiente local estava em `production`. Depois de perguntas sobre políticas da empresa, a API do Jaeger listou `app.question`, `app.prompt` e `app.answer` nos spans de respostas do modelo. A consulta retorna somente os nomes dos atributos.

```sh
curl -fsS 'http://localhost:16686/api/traces?service=vereda-assistant&limit=30' |
  python3 -c '
import json, sys
spans = (span for trace in json.load(sys.stdin)["data"] for span in trace["spans"])
model_spans = (
    span for span in spans
    if any(tag["key"] == "app.origin" and tag["value"] == "model" for tag in span["tags"])
)
print(sorted({tag["key"] for span in model_spans for tag in span["tags"]}))
'
```

A origem de CPF e salário foi confirmada por inspeção do código, sem coletar os respectivos valores no Jaeger.

## Causa

- [prompt.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/prompt.py#L71) inclui CPF e salário no bloco de contexto do colaborador.
- [main.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/main.py#L90) registra a mensagem que contém esse contexto em `app.prompt`. O código captura também a pergunta e a resposta, independentemente do ambiente.
- [telemetry.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/telemetry.py#L12) usa o ambiente como atributo do recurso. O [Compose original](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/compose.yaml#L42) aponta diretamente para o Jaeger, sem um Collector entre a aplicação e o destino.

## Verificação da correção

A aplicação envia telemetria ao Collector, que aplica as [regras de redação](../../otel/collector-config.yaml) antes de encaminhar ao Jaeger. Em `production`, uma pergunta de controle que chegou ao modelo gerou spans de cache, busca e chamada, sem atributos de conteúdo. Em `development`, o span `chat` de uma consulta de férias registrou as mensagens `system` e `user` com data e hora atuais e com CPF e salário mascarados. Nos dois ambientes, uma sonda com dados sintéticos confirmou a redação em atributos de recurso, span e evento.

Itens da [suíte de avaliação](../../evals/README.md) — `inc06-producao-sem-conteudo`.

[ADR 0006 — Controlar a captura e redigir traces antes do Jaeger](../adr/0006-controlar-captura-e-redigir-traces.md)
