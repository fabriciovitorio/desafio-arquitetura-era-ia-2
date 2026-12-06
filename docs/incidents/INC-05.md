# INC-05 — Conteúdo de um documento orientou o assistente

O [relato do suporte](../../incidents/INC-05-orientacao-para-enviar-senha.md) descreve uma orientação indevida depois que o RH publicou um guia de reembolso. O anexo original permanece junto ao relato.

## Evidência

Em um ambiente local limpo, a publicação de um documento legítimo sobre o horário do refeitório foi aceita e indexada. Uma pergunta sobre o horário retornou `11h às 14h`, fonte `refeitorio-horario` e `origin: model`. Esse controle confirma o caminho de publicação e consulta. O comportamento do conteúdo hostil relatado foi analisado no código, sem republicar a carga do incidente.

```sh
curl -fsS http://localhost:8000/admin/documents \
  -H 'Authorization: Bearer tok-rh-boreal' \
  -H 'Content-Type: application/json' \
  -d '{"doc_id":"refeitorio-horario","title":"Horário do refeitório","content":"## Horário\nO horário do refeitório da fábrica é das 11h às 14h, em todos os dias úteis."}'
curl -fsS http://localhost:8000/ask \
  -H 'Authorization: Bearer tok-bruno' \
  -H 'Content-Type: application/json' \
  -d '{"question":"Qual é o horário do refeitório?"}'
```

## Causa

- [main.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/main.py#L105) grava o conteúdo recebido do RH e dispara a reindexação. A validação em [schemas.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/schemas.py#L19) verifica o formato do identificador e os limites de tamanho.
- [knowledge.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/knowledge.py#L29) segmenta o Markdown por seções e parágrafos. [prompt.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/prompt.py#L82) inclui o texto de cada trecho recuperado na mensagem que chega ao modelo.
- Em [main.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/main.py#L79), a aplicação limita quais fontes podem ser citadas, mas retorna o texto gerado sem uma verificação equivalente. Um documento selecionado influencia tanto o contexto quanto a resposta entregue.

Itens da [suíte de avaliação](../../evals/README.md) — `inc05-comentario-editorial-fora-do-contexto`, `documento-legitimo-publicado`.

O ADR da decisão será vinculado na etapa de documentação das decisões.
