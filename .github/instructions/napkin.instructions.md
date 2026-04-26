---
applyTo: "**"
description: Adapter Copilot da skill `napkin` para este repositório.
---

# Napkin — sempre ativa

Toda sessão de trabalho neste repositório **deve** começar lendo
[`.napkin/napkin.md`](../../.napkin/napkin.md) e fazendo curadoria
imediata. Não anuncie a leitura — apenas aplique o que está registrado.

## Regras
- Tratar a napkin como **runbook curado**, não log cronológico.
- Reordenar por importância a cada leitura; mesclar duplicatas; remover
  itens obsoletos ou de baixo sinal.
- Máximo de **10 itens por categoria**.
- Toda entrada precisa de: data `[YYYY-MM-DD]`, título curto, linha
  `Do instead:` com ação concreta.

## Categorias preferidas neste repo
1. `Execution & Validation` — comandos canônicos (Docker compose, pytest,
   eval, lint) e ordem obrigatória.
2. `RAG Pipeline Guardrails` — armadilhas em retrieval/embeddings/prompts,
   bumps de `embedding_version`, fallback do Chroma/Ollama.
3. `Test Stability & Patterns` — quando rodar E2E, label `run-e2e`,
   fixtures reutilizáveis.
4. `Shell & Command Reliability` — particularidades do compose, healthcheck
   do Ollama sem `curl`, porta 5433 do Postgres host.
5. `User Directives` — preferências explícitas do usuário desta sessão.

## O que NÃO entra
- Notas pontuais de timeline.
- Pós-mortems verbosos sem ação reutilizável.
- Stack traces puros sem `Do instead`.

## Pronto para escrever
Se a napkin não existir, crie `.napkin/napkin.md` usando a estrutura
descrita na skill `napkin` (`.github/skills/napkin/SKILL.md`).

> **Override de caminho:** o `SKILL.md` upstream menciona `.claude/napkin.md`.
> Neste repositório o caminho canônico é `.napkin/napkin.md` — esta
> instruction prevalece (precedência: instruction escopada > skill).
