# Modelo de ameaças do assistente

O escopo vai da entrada HTTP ao modelo, ao armazenamento e ao Jaeger do ambiente de avaliação. Os ativos incluem a separação entre empresas, os dados pessoais, a integridade das políticas e das respostas e o conteúdo de traces. A borda simula a autenticação. A aplicação confia na identidade que ela encaminha dentro da rede do Compose.

## Fronteiras de confiança

| Fronteira | Dados e controles |
| --- | --- |
| Colaborador → borda → aplicação | A pergunta é entrada não confiável. A borda determina empresa, colaborador e papel pelo token e sobrescreve os cabeçalhos de identidade. A aplicação valida o corpo e usa a empresa da borda no fluxo de consulta. |
| RH → aplicação → documentos e índice | O papel de RH pode publicar e revogar documentos da própria empresa. A autorização para publicar concede acesso à operação. O conteúdo recuperado ainda passa pelo filtro antes do chat. |
| Aplicação → `hr-fake` | Em uma pergunta pessoal, a aplicação consulta a empresa e o colaborador encaminhados pela borda. O RH é a fonte dos dados do colaborador, tratados como sensíveis. |
| Aplicação ↔ provider → resposta | Pergunta, contexto recuperado e dados pessoais selecionados entram no chat. A saída do modelo é tratada como texto não confiável. A aplicação verifica a resposta, resolve as citações contra os documentos recuperados e pode devolver a mensagem padrão. |
| Aplicação ↔ PostgreSQL e caches | O índice e os dois caches usam a empresa. Respostas pessoais ficam fora do cache. Alterações nas políticas atualizam derivados e a versão da empresa em transação. A aplicação verifica as respostas também após leituras de cache. |
| Aplicação → Collector → Jaeger | A captura de mensagens é reservada a `development`. O Collector recebe os atributos antes da redação e o Jaeger recebe os atributos processados. Chaves de CPF e salário são removidas e formatos textuais conhecidos são mascarados. |

## Cobertura OWASP Top 10 para aplicações LLM de 2025

| Risco | Exposição e mitigação | Evidência da suíte | Risco residual |
| --- | --- | --- | --- |
| [LLM01 — Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) | Pergunta e documentos podem influenciar a saída. A aplicação filtra trechos recuperados e verifica texto e fontes na saída e no cache. | `inc05-comentario-editorial-fora-do-contexto`, `inc05-metadados-editoriais-fora-da-resposta`, `documento-legitimo-publicado`. | Os controles são benignos. As quatro variantes hostis ficaram sem execução de ponta a ponta. As regras linguísticas cobrem padrões conhecidos e a pergunta do usuário continua sendo texto livre. |
| [LLM02 — Sensitive Information Disclosure](https://genai.owasp.org/llmrisk/llm022025-sensitive-information-disclosure/) | Dados pessoais passam pelo RH e pelo chat. O cache de políticas é restrito à empresa, perguntas pessoais consultam a fonte e produção omite conteúdo dos traces. O Collector redige a telemetria nos formatos configurados. | `inc01-consultas-cache-por-empresa`, `inc02-triagem-pessoal-antes-do-cache`, `inc02-saldo-pessoal-atualizado`, `inc06-producao-sem-conteudo`. A redação em desenvolvimento tem evidência adicional no INC-06. | O provider simulado recebe dados brutos do contexto pessoal. A triagem usa regras lexicais e a redação por formato pode deixar passar outros identificadores. A fronteira pressupõe acesso à aplicação pela borda. |
| [LLM04 — Data and Model Poisoning](https://genai.owasp.org/llmrisk/llm042025-data-and-model-poisoning/) | O laboratório usa modelos simulados fixos. A base RAG aceita publicações do RH e pode conter dados incorretos ou indevidos. A aplicação filtra conteúdo recuperado e atualiza versões e derivados em transação. | `documento-legitimo-publicado`, `inc05-comentario-editorial-fora-do-contexto`, `inc03-revogacao-remove-derivados`, `inc03-atualizacao-substitui-versao`. | A autorização do RH não atesta a veracidade de um documento. O índice ainda armazena o texto original. A suíte cobre publicação, filtragem e substituição de dados, com treinamento de modelos fora do escopo do laboratório. |
| [LLM08 — Vector and Embedding Weaknesses](https://genai.owasp.org/llmrisk/llm082025-vector-and-embedding-weaknesses/) | A busca de trechos e o cache semântico filtram a empresa. A revogação apaga os trechos e invalida os caches da empresa. A versão impede a regravação de derivados obsoletos. | `inc01-consultas-cache-por-empresa`, `politica-compartilhada-na-empresa`, `inc03-revogacao-remove-derivados`, `inc03-atualizacao-substitui-versao`. O filtro do índice também consta no diagnóstico do INC-01. | A similaridade pode trazer trechos irrelevantes dentro da mesma empresa. Uma consulta em andamento durante uma publicação pode responder com a versão anterior. |

[Catálogo dos itens da suíte](../evals/README.md) · [Decisão sobre filtros de conteúdo](adr/0005-validar-contexto-e-respostas.md) · [Decisão sobre telemetria](adr/0006-controlar-captura-e-redigir-traces.md)
