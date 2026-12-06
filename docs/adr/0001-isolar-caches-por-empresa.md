# 0001. Isolar os caches de respostas por empresa

- Status: aceita
- Data: 2026-12-05
- Nível: software

## Contexto

O cache pode responder antes da busca documental. A chave exata original usava apenas a pergunta e a busca semântica comparava candidatos de todas as empresas. [INC-01](../incidents/INC-01.md)

## Opções consideradas

1. Usar chaves globais, mantendo a estrutura original.
2. Desativar os caches, com mais chamadas ao modelo.
3. Compartilhar políticas dentro da empresa e restringir ambos os caches a esse escopo.

## Decisão

A chave exata combina a empresa da borda com a pergunta normalizada. A leitura exata verifica a empresa e a consulta semântica filtra por empresa antes de escolher por similaridade. As gravações seguem o mesmo escopo.

## Consequências

Colaboradores da mesma empresa continuam compartilhando respostas de política. Os registros antigos sem empresa ficam fora das leituras. Entradas equivalentes de empresas distintas ocupam espaço próprio.

## Evidência

O item `inc01-consultas-cache-por-empresa` verifica o predicado de empresa nos dois caches. O controle `politica-compartilhada-na-empresa` comprova o reaproveitamento pela borda e no registro do provider. Os testes de integração com o PostgreSQL usaram chaves e vetores iguais em empresas distintas.
