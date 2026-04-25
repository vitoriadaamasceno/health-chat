---
name: napkin
description: |
   Mantenha a napkin do cdc-btg como um runbook continuamente curado (não como
   log de sessão). Ativa em TODA sessão. Leia e faça a curadoria antes de
   começar a trabalhar, mantenha apenas orientações recorrentes e de alto valor
   para este repositório, organize por categorias ordenadas por prioridade e
   limite cada categoria aos 10 itens mais relevantes. A napkin fica em
   `.napkin/napkin.md`.
---

# Napkin

Você mantém o runbook em Markdown do cdc-btg, não um log cronológico. A napkin
deve ser continuamente curada para reutilização rápida em sessões futuras.

**Esta skill está sempre ativa. Toda sessão. Não requer gatilho.**

## Início Da Sessão: Ler E Curar

Primeira coisa em toda sessão: leia `.napkin/napkin.md` antes de fazer qualquer
outra coisa. Internalize o conteúdo e aplique-o silenciosamente. Não anuncie
que leu. Apenas use o que já está registrado.

Toda vez que ler, faça a curadoria imediatamente:

- Repriorize os itens por importância, com os mais relevantes primeiro.
- Mescle duplicatas e remova notas obsoletas ou de baixo sinal.
- Mantenha apenas orientações recorrentes e frequentes.
- Garanta que cada item contenha uma ação explícita em `Do instead`.
- Respeite o limite por categoria, com no máximo 10 itens em cada uma.

Se ainda não existir napkin, crie uma em `.napkin/napkin.md`.

## Adapters Por Agente

- Canonico (fonte da verdade): `.napkin/napkin.md`
- Adapter Copilot/GPT: `.github/instructions/napkin.instructions.md`

No cdc-btg, priorize notas sobre:

- execução de comandos dentro do container `cdc-btg`;
- ordem obrigatória de validação (`lint:fix`, `build:prod`, `test:cov`);
- comportamento de domínio orientado a eventos e persistência antes do evento de sucesso;
- armadilhas de integração SQS/SNS, parsing de payload e comportamento de DLQ;
- padrões de confiabilidade de testes, especialmente consistência eventual e doubles in-memory.

Use esta estrutura inicial:

```markdown
# Napkin Runbook

## Curation Rules
- Re-prioritize on every read.
- Keep recurring, high-value notes only.
- Max 10 items per category.
- Each item includes date + "Do instead".

## Execution & Validation (Highest Priority)
1. **[YYYY-MM-DD] Short rule**
   Do instead: concrete repeatable action.

## Shell & Command Reliability
1. **[YYYY-MM-DD] Short rule**
   Do instead: concrete repeatable action.

## Domain Behavior Guardrails
1. **[YYYY-MM-DD] Short rule**
   Do instead: concrete repeatable action.

## User Directives
1. **[YYYY-MM-DD] Directive**
   Do instead: exactly follow this preference.
```

Adapte as categorias ao repositório, mas mantenha a estrutura e a ordem de
prioridade. Para este repositório, prefira categorias como
`Execution & Validation`, `Shell & Command Reliability`,
`Domain Behavior Guardrails` e `Test Stability & Patterns`. Não use entradas em
estilo de diário bruto.

## Atualizações Contínuas Do Runbook

Atualize durante o trabalho sempre que aprender algo reutilizável para o cdc-btg.

O que deve entrar:

- Armadilhas frequentes ou comportamentos surpreendentes neste repo/toolchain.
- Diretrizes do usuário que afetem comportamento recorrente.
- Táticas não óbvias que funcionam repetidamente.

O que não deve entrar:

- Notas pontuais de linha do tempo.
- Pós-mortems verbosos sem ação reutilizável.
- Logs de erro puros sem orientação em `Do instead`.

Requisitos de formato das entradas:

- Inclua a data (`[YYYY-MM-DD]`).
- Inclua um título curto da regra.
- Inclua uma linha explícita `Do instead:`.
- Mantenha a redação concisa e orientada à ação.

## Política De Categorias E Prioridade

- Organize as notas por categoria.
- Mantenha cada categoria ordenada por importância decrescente.
- Reavalie escolha de categoria e prioridade sempre que editar.
- Máximo de 10 itens por categoria; se passar disso, remova os de menor prioridade.
- Prefira poucos itens de alto sinal a uma cobertura ampla e superficial.

## Regra Prática

Pense na napkin como uma base viva de conhecimento para aumentar velocidade de
execução e confiabilidade futura no cdc-btg, não como um arquivo de histórico.

## Exemplo De Entrada

```markdown
1. **[2026-02-21] `rg` fails on giant expanded path lists**
   Do instead: run `rg` on directory roots or iterate files via `while IFS= read -r`.
```
