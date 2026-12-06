# 0007. Bloquear regressões pela comparação pareada

- Status: aceita
- Data: 2026-12-05
- Nível: solução

## Contexto

Uma média global pode esconder a regressão de um incidente. Um erro de infraestrutura também pode impedir a execução do teste e precisa ser distinguido de uma falha de critério.

## Opções consideradas

1. Comparar uma taxa geral de aprovação.
2. Comparar por ID e permitir apenas falhas já conhecidas em itens não críticos.
3. Exigir aprovação incondicional de todos os itens e descartar a baseline histórica.

## Decisão

A suíte gera um relatório comum ao CLI e ao CI. O gate associa cada ID à baseline congelada e reprova regressões, falhas críticas, falhas em itens novos, IDs ausentes e erros de avaliação.

## Consequências

A saída identifica o ID, o estado anterior, o atual e o motivo. Remover ou renomear um ID da baseline reprova o gate. A validação depende de um ambiente limpo para que caches e traces anteriores não contaminem as leituras.

## Evidência

A versão atual aprovou 22 itens. A execução local com `app/` da tag reprovou nove itens. Com a aplicação parada, o gate registrou 19 erros. O PR de controle reprovou só `inc04-prefixo-reaproveitado`. [Execuções no README](../../README.md#gate-e-ci)
