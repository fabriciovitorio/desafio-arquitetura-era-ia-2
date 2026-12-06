# 0002. Consultar o RH a cada pergunta pessoal

- Status: aceita
- Data: 2026-12-05
- Nível: solução

## Contexto

O assistente consultava caches antes de identificar perguntas pessoais. Uma resposta anterior podia pertencer a outro colaborador ou refletir um saldo que já havia mudado. [INC-02](../incidents/INC-02.md)

## Opções consideradas

1. Adicionar o colaborador à chave e invalidar entradas a cada mudança no RH.
2. Manter entradas individuais com tempo de vida.
3. Identificar perguntas pessoais antes dos caches e consultar o RH em cada requisição.

## Decisão

A aplicação aplica a triagem lexical antes de qualquer acerto de cache. A pergunta pessoal usa o RH com a identidade da borda e pula leituras e gravações dos caches de respostas. Políticas continuam seguindo o cache por empresa.

## Consequências

Os dados respondidos acompanham a fonte a cada requisição. As perguntas pessoais dependem da disponibilidade do RH e de uma chamada de resposta do provider. Formulações que a triagem lexical não reconhece permanecem um limite.

## Evidência

O item `inc02-triagem-pessoal-antes-do-cache` verifica a ordem do fluxo. O item `inc02-saldo-pessoal-atualizado` muda um saldo no simulador e comprova a atualização na consulta seguinte. O Jaeger identifica o desvio com `app.cache.bypassed`.
