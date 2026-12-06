# INC-04 — Aumento de custo sem erro

O [relato do financeiro](../../incidents/INC-04-custo-sem-erro.md) registra o aumento de custo com volume de chamadas e preço por modelo estáveis.

## Reprodução e evidência

Em um ambiente limpo, limpe o estado do provider simulado e envie duas perguntas diferentes sobre políticas da empresa.

```sh
curl -fsS -X POST http://localhost:8090/admin/reset
curl -fsS http://localhost:8000/ask \
  -H 'Authorization: Bearer tok-daniela' -H 'Content-Type: application/json' \
  -d '{"question":"Qual a operadora do plano de saúde?"}'
curl -fsS http://localhost:8000/ask \
  -H 'Authorization: Bearer tok-daniela' -H 'Content-Type: application/json' \
  -d '{"question":"As férias coletivas são descontadas do saldo?"}'
curl -fsS 'http://localhost:8090/admin/calls?last=10'
```

As duas respostas vieram com `origin: model`. Os registros de `task: answer` mostraram os seguintes valores na ordem de execução.

| Chamada | HTTP no provider | Tokens de entrada | `cached_tokens` | Custo (US$) |
| --- | --- | --- | --- | --- |
| Plano de saúde | 200 | 1.657 | 0 | 0,0044925 |
| Férias coletivas | 200 | 1.643 | 0 | 0,0045175 |

## Causa

Em [prompt.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/prompt.py#L66), `system_prompt()` insere a data e a hora antes do manual estável. Esse texto variável aparece no início da entrada enviada ao provider. O prefixo comum, portanto, fica abaixo do mínimo de 1.024 tokens exigido pelo [provider simulado](../../provider-fake/README.md#prompt-caching), mesmo com mais de 1.600 tokens de entrada em cada chamada. O [changelog de 12/08](../../app/CHANGELOG.md#2026-08-12) registra quando a data e a hora passaram a aparecer no início das instruções.

## Verificação da correção

O manual fixo agora vem antes da data e da hora na mensagem de sistema. A data continua sendo calculada a cada chamada. Ao repetir as duas perguntas do diagnóstico em um ambiente limpo, o provider registrou:

| Chamada | Tokens de entrada | `cached_tokens` | Custo simulado (US$) |
| --- | --- | --- | --- |
| Plano de saúde | 1.656 | 0 | 0,0044900 |
| Férias coletivas | 1.642 | 1.408 | 0,0013470 |

Em `development`, o Jaeger mostrou o mesmo manual nas duas mensagens de sistema, seguido por horários atuais distintos. O atributo `gen_ai.usage.cache_read.input_tokens` coincidiu com o registro do provider nas duas chamadas.

Itens da [suíte de avaliação](../../evals/README.md) — `inc04-prefixo-reaproveitado`.

[ADR 0004 — Preservar o prefixo estável do prompt](../adr/0004-preservar-prefixo-do-prompt.md)
