# 0004. Preservar o prefixo estável do prompt

- Status: aceita
- Data: 2026-12-05
- Nível: software

## Contexto

A introdução do horário no início da mensagem de sistema reduziu a zero o reaproveitamento observado no provider. O cache exige um prefixo comum de pelo menos 1.024 tokens. [INC-04](../incidents/INC-04.md)

## Opções consideradas

1. Manter o horário no início do prompt.
2. Retirar o horário e perder essa informação na resposta.
3. Manter o manual fixo no início e passar o horário depois do manual.

## Decisão

A mensagem de sistema começa pelo manual fixo e termina com data e hora calculadas na chamada. A pergunta e o contexto variável seguem na mensagem de usuário.

## Consequências

Duas chamadas que chegam ao modelo podem reaproveitar o prefixo mesmo em horários diferentes. Alterações no manual podem invalidar o reaproveitamento até que o novo prefixo seja usado.

## Evidência

O item `inc04-prefixo-reaproveitado` confere o segundo registro de resposta em `/admin/calls`. Na verificação local, o reaproveitamento subiu de 0 para 1.408 tokens. O Jaeger em desenvolvimento mostrou horários distintos e o mesmo valor de tokens do provider.
