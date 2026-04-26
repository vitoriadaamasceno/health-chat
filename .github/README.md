# `.github/` — Sistema de IA do repositório

Este diretório concentra **toda a customização de IA** (GitHub Copilot)
deste projeto, além dos workflows de CI/CD. O objetivo é que o
comportamento do Copilot seja **previsível, escalável e fácil de
manter** — qualquer dev (humano ou agente) deve conseguir achar o que
precisa em segundos.

> **Idioma:** documentação, instruções e mensagens de commit em
> **pt-BR**. Identificadores de código permanecem em inglês.

---

## 1. Estrutura

```
.github/
├── README.md                       ← você está aqui (visão geral do sistema)
├── copilot-instructions.md         ← instruções globais (sempre ativas)
├── instructions/                   ← regras escopadas por área (applyTo)
│   ├── README.md                   ← convenções + índice
│   ├── python-backend.instructions.md
│   ├── rag-services.instructions.md
│   ├── frontend-streamlit.instructions.md
│   ├── tests.instructions.md
│   ├── docs-adr.instructions.md
│   ├── workflow-checklist.instructions.md   (meta — checklist de PR)
│   └── napkin.instructions.md               (meta — runbook do repo)
├── skills/                         ← skills empacotadas (não editar)
│   ├── napkin/
│   └── skill-creator/
└── workflows/                      ← GitHub Actions (CI/CD real)
    ├── backend-ci.yml
    └── ci.yml
```

E, fora de `.github/`, complementam o sistema:

- [`.napkin/napkin.md`](../.napkin/napkin.md) — runbook curado (top 10
  por categoria), ativado pela skill `napkin`.
- [`docs/adr/`](../docs/adr/) — decisões arquiteturais (ADRs).

---

## 2. Como o Copilot consome estes arquivos

| Arquivo / pasta | Quando carrega | Para que serve |
|---|---|---|
| `copilot-instructions.md` | **Sempre** | Visão geral confiável, comandos canônicos, layout |
| `instructions/*.instructions.md` | Quando o arquivo editado bate com `applyTo` | Regras específicas (backend, frontend, RAG, testes, docs) |
| `instructions/napkin.instructions.md` + `workflow-checklist.instructions.md` | `applyTo: "**"` (sempre) | Disciplina meta (curar napkin, checklist de finalização) |
| `skills/*/SKILL.md` | Quando a descrição da skill bate com a intenção | Workflows especializados encapsulados |
| `.napkin/napkin.md` | Início de cada sessão (via skill `napkin`) | Armadilhas e comandos não-óbvios deste repo |

Hierarquia de precedência (em caso de conflito): **prompt > skill >
instruction escopada > `copilot-instructions.md`**. Quando perceber
conflito real, abra ADR.

---

## 3. Como adicionar coisas novas

### Nova instruction (regra escopada)
1. Cria `<area>-<topico>.instructions.md` em `instructions/`.
2. Frontmatter obrigatório:
   ```yaml
   ---
   applyTo: "backend/app/api/**/*.py"   # glob, único
   description: Frase curta (≤ 100 chars).
   ---
   ```
3. Conteúdo curto, acionável, sem redundância com outros arquivos.
   Veja convenções em [`instructions/README.md`](instructions/README.md).

### Nova skill
Use a skill `skill-creator` (`.github/skills/skill-creator/`). Não crie
skills à mão.

### Nova decisão arquitetural
ADR em `docs/adr/NNNN-titulo.md`. Regras em
[`instructions/docs-adr.instructions.md`](instructions/docs-adr.instructions.md).

---

## 4. Princípios de escrita

Toda instrução / prompt deste diretório segue:

1. **Curta e acionável.** Imperativo direto ("Use X", "Não faça Y").
   Evite "considere", "talvez", "geralmente".
2. **Sem redundância.** Se já está em `copilot-instructions.md` ou em
   outra instruction, **referencie** com link relativo, não duplique.
3. **Exemplos só quando o padrão for não-óbvio.** Bloco de código com
   o comando exato, não pseudocódigo.
4. **Escopo único por arquivo.** Uma instruction = um `applyTo` = um
   tema. Se está crescendo demais, divida.
5. **Datada quando for armadilha temporal.** Use `[YYYY-MM-DD]` em
   itens da napkin e em decisões pinadas (versões, modelos).

---

## 5. Manutenção & evolução

Para evitar entropia ao longo do tempo:

- **Revisão trimestral:** abrir uma issue `chore: revisar .github/`
  para checar arquivos obsoletos, links quebrados, redundância
  acumulada.
- **Toda mudança em `app/services/` ou `app/config.py`:** revisar se
  alguma instruction precisa atualizar (especialmente
  `rag-services.instructions.md`).
- **Toda mudança de versão pinada (Streamlit, FastAPI, modelo
  Ollama):** atualizar ADR + instruction correspondente + napkin.
- **Toda armadilha encontrada em debugging:** registrar na napkin
  (`.napkin/napkin.md`) seguindo formato `[data] título / Do instead:`.
- **Quando `copilot-instructions.md` passar de ~250 linhas:** mover
  detalhes para instructions escopadas; o arquivo global deve ser
  índice + bootstrap, não enciclopédia.

Limites duros:

| Arquivo | Limite | Por quê |
|---|---|---|
| `copilot-instructions.md` | ~250 linhas | Carrega sempre — custo de contexto |
| `instructions/*.instructions.md` | ~120 linhas | Idem, quando aplica |
| Categoria de napkin | 10 itens | Sinal vs. ruído |
---

## 6. Workflows de CI

`workflows/` contém **CI real** (não é IA). Não mexer sem ler:

- [`workflows/backend-ci.yml`](workflows/backend-ci.yml) — autoritativo
  para qualidade do backend (lint + pytest + cov ≥ 90% + eval, e job
  `e2e` gateado por label `run-e2e`).
- [`workflows/ci.yml`](workflows/ci.yml) — smoke do `docker compose up`.

Detalhes em [`copilot-instructions.md`](copilot-instructions.md) §2.4.
