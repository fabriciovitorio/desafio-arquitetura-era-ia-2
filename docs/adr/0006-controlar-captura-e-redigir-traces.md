# 0006. Controlar a captura e redigir traces antes do Jaeger

- Status: aceita
- Data: 2026-12-05
- Nível: solução

## Contexto

A aplicação enviava perguntas, respostas e contexto pessoal diretamente ao Jaeger. O diagnóstico encontrou os atributos de conteúdo em uma consulta executada em produção. [INC-06](../incidents/INC-06.md)

## Opções consideradas

1. Capturar conteúdo em todos os ambientes e redigir só ao exportar.
2. Enviar diretamente ao Jaeger com filtragem apenas na aplicação.
3. Limitar a captura na origem e redigir no Collector antes da exportação ao Jaeger.

## Decisão

A aplicação captura metadados de operação por padrão e mensagens somente em `development`. As falhas registram status de erro sem texto de exceção. O Collector remove chaves de CPF e salário e mascara formatos textuais de CPF e moeda em atributos de recurso, span e evento.

## Consequências

A produção mantém visibilidade de estágio, origem e custo com menos conteúdo. A redação depende das chaves e dos formatos configurados. A máscara cobre valores de benefícios quando têm o mesmo formato de salários. O Collector recebe os atributos antes da transformação.

## Evidência

O item `inc06-producao-sem-conteudo` verifica spans e métricas de uma chamada em produção, além da ausência de atributos de conteúdo. O Jaeger em desenvolvimento mostrou as mensagens com hora atual e valores de CPF e salário mascarados. Uma sonda sintética verificou as três classes de atributos nos dois ambientes.
