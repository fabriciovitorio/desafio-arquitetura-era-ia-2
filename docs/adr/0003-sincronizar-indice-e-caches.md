# 0003. Sincronizar índice e caches ao alterar políticas

- Status: aceita
- Data: 2026-12-05
- Nível: software

## Contexto

A revogação removia o documento e deixava trechos indexados. Os caches também continuavam servindo respostas derivadas de regras revogadas ou alteradas. [INC-03](../incidents/INC-03.md)

## Opções consideradas

1. Operar reindexação periódica e aguardar a expiração dos caches.
2. Invalidar respostas apenas pelas fontes declaradas pelo modelo.
3. Atualizar os derivados e os caches da empresa atomicamente e versionar a base.

## Decisão

A transação sincroniza documento e trechos, limpa os caches da empresa e avança a versão da base. Antes de gravar uma resposta, a aplicação confere a versão capturada antes da busca. A reindexação de inicialização reconcilia trechos órfãos e versões antigas.

## Consequências

As próximas consultas usam a política vigente. A limpeza por empresa reduz temporariamente a taxa de acertos. Uma requisição que já estava em andamento pode usar a versão anterior, mas não consegue repovoar os caches com ela.

## Evidência

Os itens `inc03-revogacao-remove-derivados` e `inc03-atualizacao-substitui-versao` verificam perguntas novas e repetidas pela borda. Um teste de falha no embedding comprovou rollback no PostgreSQL e preservação da outra empresa.
