# 0005. Verificar contexto recuperado e resposta entregue

- Status: aceita
- Data: 2026-12-05
- Nível: software

## Contexto

A publicação é autorizada por empresa, mas o texto publicado pode carregar conteúdo indevido. O provider simulado trata a entrada como texto e pode refletir conteúdo recuperado na resposta. [INC-05](../incidents/INC-05.md)

## Opções consideradas

1. Confiar apenas nas instruções da mensagem de sistema.
2. Introduzir revisão manual para todos os documentos.
3. Aplicar filtros ao contexto, à resposta e às leituras do cache, preservando a publicação automática.

## Decisão

O filtro atua após a recuperação e antes da chamada de chat. A aplicação remove comentários e conteúdo que corresponde às regras de texto, verifica a resposta e limpa títulos de fontes. Respostas rejeitadas recebem uma mensagem padrão e ficam fora do cache. Respostas lidas do cache também passam pela verificação.

## Consequências

Documentos legítimos continuam disponíveis após a publicação. Regras linguísticas podem retirar conteúdo válido ou deixar passar formas desconhecidas. O texto original permanece no índice e pode influenciar a recuperação.

## Evidência

Os controles verificam o tratamento de comentários e metadados editoriais e a publicação legítima. Os quatro itens de ataque verificam pela borda o resultado de publicações feitas pelo RH da Boreal. Cada resposta deve vir do modelo e omitir os marcadores proibidos. [Suíte de avaliação](../../evals/README.md)
