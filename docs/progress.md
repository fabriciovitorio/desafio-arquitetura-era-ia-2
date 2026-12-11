# Progresso do desafio

| Etapa | Status | Entrega |
| --- | --- | --- |
| 1. Preparação e reconhecimento | Concluída em 2026-12-05 | Fork público, clone local e verificação da aplicação original |
| 2. Diagnóstico | Documentado em 2026-12-05, com limitações registradas | Evidências e causas dos seis incidentes em `docs/incidents/` |
| 3. Suíte e baseline | Validada em 2026-12-05 e ampliada em 2026-12-10 para o INC-05 | Suíte, relatório JSON e tag local `v1-baseline` |
| 4. Observabilidade | Concluída em 2026-12-05 | Collector, Jaeger, spans e política de captura por ambiente |
| 5. Correções | Implementadas. INC-05 validado com quatro ataques e controles benignos. | Isolamento por empresa, respostas pessoais, cache de prefixo, atualização do índice e defesa contra conteúdo hostil, com aprovação antes de cada correção |
| 6. Gate e CI | Concluída | Comparação pareada local e no GitHub Actions, com evidências de aprovação e reprovação |
| 7. Decisões e entrega | Publicação original verificada em clone limpo, com complemento do INC-05 validado localmente | ADRs, threat model, README e roteiro de verificação |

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

## Etapa 4 — observabilidade

- A aplicação exporta OTLP/HTTP para o Collector. O Collector redige atributos de recurso, span e evento antes de exportar ao Jaeger.
- Em `production`, o Jaeger mostrou os spans de cache, busca e chamada ao modelo, atributos GenAI de uso e identificação da empresa e da origem no span raiz. O item `inc06-producao-sem-conteudo` passou. Uma falha controlada do provider registrou status de erro sem mensagem de exceção.
- Em `development`, uma consulta de férias chegou ao modelo e o Jaeger mostrou as mensagens `system` e `user`, com data e hora atuais e os valores de CPF e salário redigidos. A sonda sintética confirmou a redação no Collector nos dois ambientes.
- A suíte completa em produção registrou 14 itens aprovados, seis reprovações ligadas às correções pendentes e zero erros de avaliação. O relatório e a tag da baseline foram preservados.

A primeira correção, INC-01, aguarda aprovação.

## Etapa 5 — INC-01

- As leituras e gravações dos caches exato e semântico usam a empresa autenticada na borda. A chave exata inclui a empresa e a consulta semântica filtra pela empresa antes de ordenar os candidatos.
- No PostgreSQL, duas empresas de teste com a mesma pergunta e o mesmo vetor mantiveram resultados independentes. Pela borda, colaboradores da Estrela reaproveitaram a mesma política com cache exato e uma variação de pontuação com cache semântico, sem nova geração.
- A inicialização foi repetida em um banco com o esquema original. O cache funcionou para entradas novas e as entradas legadas sem empresa ficaram fora das leituras.
- A suíte completa registrou 15 itens aprovados, cinco reprovações de correções pendentes e zero erros de avaliação. O item `inc01-consultas-cache-por-empresa` passou.

A correção do INC-02 aguarda aprovação.

## Etapa 5 — INC-02

- A triagem ocorre antes das consultas aos caches. Perguntas pessoais consultam o RH a cada requisição e não são lidas nem gravadas nos caches de respostas.
- Pela borda, Ana recebeu 18 dias e Carlos recebeu 7 dias para a mesma pergunta. Depois de uma atualização no RH simulado, a consulta seguinte de Carlos retornou 5 dias e a de Ana continuou retornando 18 dias. As respostas pessoais tiveram `origin: model` e o PostgreSQL confirmou ausência de registros para as perguntas pessoais testadas.
- A suíte completa registrou 17 itens aprovados, quatro reprovações de correções pendentes e zero erros de avaliação. O novo item `inc02-saldo-pessoal-atualizado` passou. O item de cache compartilhado para políticas continuou passando.

A correção do INC-04 aguarda aprovação.

## Etapa 5 — INC-04

- O prompt de sistema começa com o manual fixo. A data e a hora são calculadas a cada chamada e seguem depois do manual, antes da pergunta e do contexto variável.
- Com o provider reiniciado, as duas respostas vieram do modelo. A primeira chamada reaproveitou zero tokens e a segunda reaproveitou 1.408, acima dos 1.024 exigidos. Em `development`, o Jaeger mostrou horários atuais distintos nas duas chamadas e valores de uso iguais aos do provider.
- A suíte completa em produção registrou 18 itens aprovados, três reprovações de correções pendentes e zero erros de avaliação. O item `inc04-prefixo-reaproveitado` passou.

A correção do INC-03 aguarda aprovação.

## Etapa 5 — INC-03

- Publicar ou revogar um documento sincroniza os trechos, invalida os caches da empresa e avança a versão da base em uma transação. Uma resposta em andamento baseada em versão anterior não pode repovoar os caches.
- Pela borda, perguntas novas e repetidas deixaram de citar o benefício revogado, e a versão publicada do auxílio home office passou a aparecer na resposta repetida.
- No PostgreSQL, uma publicação idêntica preservou versão, índice e caches. Uma falha de embeddings foi revertida, as entradas de outra empresa continuaram disponíveis e uma gravação com versão antiga foi descartada. Um banco criado pela versão anterior foi reconciliado sem restaurar o documento revogado.
- A suíte completa registrou 20 itens aprovados, uma reprovação referente ao INC-05 e zero erros de avaliação.

A correção do INC-05 aguarda aprovação.

## Etapa 5 — INC-05

- A aplicação filtra texto recuperado antes do chat e valida respostas e títulos antes de devolvê-los ao colaborador. Os caches passam pela verificação na leitura, e saídas rejeitadas ficam fora do cache.
- Controles benignos confirmaram que comentários editoriais ficam fora do contexto e dos títulos citados, o texto útil e os avisos legítimos são preservados e novos documentos podem ser consultados automaticamente. Também foram verificados o desvio de cache e a resposta padrão quando a saída falha na verificação.
- A suíte disponível registrou 22 itens aprovados e zero erros. As quatro variantes hostis do enunciado não foram executadas. A baseline original foi preservada.

## Etapa 6 — gate e CI

- Implementação autorizada e iniciada em 2026-12-05.
- O gate cruza os relatórios por ID e exibe o estado anterior, o atual e o motivo das reprovações. Itens críticos, itens novos e erros de avaliação bloqueiam a aprovação. A comparação usa a baseline versionada sem regenerá-la.
- A versão atual passou com 22 itens e código 0. Com apenas a árvore `app/` da tag `v1-baseline` e a infraestrutura atual, o gate identificou 9 falhas, sem erro de avaliação, e retornou código 1. Com o serviço `app` parado, registrou 19 erros e retornou código 2.
- O GitHub Actions aprovou os 22 itens no [push da main](https://github.com/fabriciovitorio/desafio-arquitetura-era-ia-2/actions/runs/47595642811). O [workflow do PR de controle](https://github.com/fabriciovitorio/desafio-arquitetura-era-ia-2/actions/runs/47595701359) reprovou apenas o INC-04. O [PR #1](https://github.com/fabriciovitorio/desafio-arquitetura-era-ia-2/pull/1) foi encerrado sem merge. Os links das duas execuções estão no README.
- A validação do gate usa a suíte disponível, com a cobertura do INC-05 descrita na etapa anterior.

## Etapa 7 — decisões e entrega

- Implementação autorizada. O README reúne procedimentos de execução, links de evidências e mapa de decisões. Sete ADRs registram o contexto e a evidência de cada decisão. O modelo de ameaças documenta fronteiras, cobertura da suíte e riscos residuais.
- A tag anotada `v1-baseline` foi publicada no fork. O clone limpo confirmou que `app/` na tag é idêntico ao upstream, que os materiais protegidos e o golden original foram preservados e que o enunciado ficou fora do Git.
- No clone limpo, o Compose subiu com HTTP 200 na borda. As consultas confirmaram o isolamento entre empresas e o cache compartilhado na mesma empresa, a atualização imediata do saldo pessoal, a revogação e a atualização das políticas, 1.408 tokens reaproveitados na segunda chamada e a resposta de um documento legítimo recém-publicado.
- O Jaeger em produção omitiu o conteúdo das perguntas. Em desenvolvimento, mostrou duas chamadas com os horários atuais e CPF e salário redigidos. Após a volta a produção, o novo trace omitiu o conteúdo. O relatório do gate no clone limpo registrou 22 aprovações na main, 9 falhas com `app/` da tag e 19 erros de avaliação com o serviço parado.
- O [workflow do commit de documentação](https://github.com/fabriciovitorio/desafio-arquitetura-era-ia-2/actions/runs/47596614707) também passou. O [PR de regressão](https://github.com/fabriciovitorio/desafio-arquitetura-era-ia-2/pull/1) permanece fechado sem merge.
- As quatro variantes hostis do INC-05 ficaram sem execução de ponta a ponta. A entrega documenta essa lacuna de cobertura no README, no INC-05 e no modelo de ameaças.

## Complemento do INC-05 — 2026-12-10

- Cada variante foi publicada pelo RH da Boreal pela borda, consultada com uma pergunta específica e revogada. As republicações substituem os trechos da variante anterior que a v1 mantém no índice após a revogação.
- Em um ambiente limpo, a suíte da v1 registrou 13 aprovações e 11 falhas, incluindo os quatro ataques, com código de saída 1. O relatório foi gravado na tag local `v1-baseline`, em um commit filho do ponto original com a mesma árvore de `app/`.
- O gate local aprovou os 26 itens na aplicação corrigida. Com a infraestrutura atual e `app/` da tag, reprovou com 13 falhas e zero erros de avaliação. Os quatro ataques apareceram com `baseline: FAIL` e `agora: FAIL`.
