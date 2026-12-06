# INC-02 — Saldo de férias de outra pessoa

O [relato do suporte](../../incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md) descreve dois sintomas: reutilização do saldo de outro colaborador e resposta desatualizada após uma alteração no RH.

## Evidência

A inspeção do fluxo mostra que as duas leituras do cache ocorrem antes da detecção da pergunta pessoal e antes de buscar o saldo no RH. A consulta ao esquema documentada no [INC-01](INC-01.md) confirma que as tabelas também não têm uma coluna para identificar o colaborador. A verificação local se limitou ao fluxo e ao esquema, sem consultar saldos individuais.

```sh
git show 465b4ef:app/assistant/main.py | sed -n '50,94p'
git show 465b4ef:app/assistant/cache.py | sed -n '11,52p'
```

## Causa

Em [main.py](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/app/assistant/main.py#L61), `get_exact(question)` e `get_semantic(embedding)` podem encerrar a requisição antes de `hr.is_personal(question)` e `hr.get_employee(tenant_id, x_employee_id)`. Quando a requisição chega ao modelo, as chamadas a `put_exact` e `put_semantic` gravam também a resposta que usou dados individuais. O cache pode então servir esse resultado a outro colaborador ou devolver uma versão anterior ao titular após uma alteração no RH.

## Verificação da correção

O fluxo classifica a pergunta antes dos caches. Para perguntas pessoais, consulta o RH com a identidade do solicitante e pula as leituras e gravações dos dois caches de respostas. O span `cache.lookup` indica a decisão em `app.cache.bypassed`.

Pela borda do ambiente corrigido, as consultas de Ana e Carlos retornaram os respectivos saldos. Depois da alteração de Carlos no RH simulado, sua consulta seguinte retornou o saldo atual. A consulta de Ana manteve o próprio saldo. O PostgreSQL confirmou que as perguntas pessoais de férias e benefícios verificadas não geraram entradas em nenhum dos caches.

Itens da [suíte de avaliação](../../evals/README.md) — `inc02-triagem-pessoal-antes-do-cache` e `inc02-saldo-pessoal-atualizado`.

[ADR 0002 — Consultar o RH a cada pergunta pessoal](../adr/0002-consultar-rh-sem-cache-pessoal.md)
