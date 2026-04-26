# `instructions/` — regras escopadas

Cada arquivo aqui define **regras que o Copilot deve seguir quando edita
arquivos que casam com `applyTo`**. Carregam-se automaticamente; o
usuário não precisa invocá-los.

> Visão geral do sistema completo:
> [`.github/README.md`](../README.md).

---

## Índice atual

| Arquivo | `applyTo` | Tema |
|---|---|---|
| [`python-backend.instructions.md`](python-backend.instructions.md) | `backend/**/*.py` | Estilo Python, FastAPI, config, DB, exceções |
| [`rag-services.instructions.md`](rag-services.instructions.md) | `backend/app/services/**/*.py` | Pipeline RAG: retrieval, embeddings, prompts, fallback |
| [`frontend-streamlit.instructions.md`](frontend-streamlit.instructions.md) | `frontend/**/*.py` | Streamlit 1.28.1, camadas, api_client |
| [`tests.instructions.md`](tests.instructions.md) | `**/tests/**/*.py` | Pytest, fixtures, marcadores, E2E |
| [`docs-adr.instructions.md`](docs-adr.instructions.md) | `docs/**/*.md` | Quando criar ADR + formato |
| [`workflow-checklist.instructions.md`](workflow-checklist.instructions.md) | `**` (meta) | Checklist obrigatório de finalização |
| [`napkin.instructions.md`](napkin.instructions.md) | `**` (meta) | Curadoria do runbook `.napkin/napkin.md` |

Os dois últimos são **meta-instruções** (disciplinam o processo de
trabalho, não um arquivo). Mantenha pelo menos um espaço visual entre
eles e os demais ao listar.

---

## Convenções obrigatórias

### Naming
- Padrão: `<area>-<topico>.instructions.md`.
  - `area` ∈ `backend | frontend | docs | tests | workflow | napkin`.
  - `topico` curto, kebab-case.
- Extensão **dupla** `.instructions.md` é exigida pelo VS Code Copilot
  para reconhecer o arquivo.

### Frontmatter (obrigatório)
```yaml
---
applyTo: "<glob único>"
description: Frase curta (≤ 100 chars) explicando o escopo.
---
```

- `applyTo` **com aspas** (string contendo glob).
- `description` **sem aspas** (texto livre, 1 linha).

- `applyTo` aceita um único glob string. Para múltiplos paths, prefira
  dividir em arquivos separados (mais previsível) ou usar `{a,b}`.
- `description` aparece no UI do VS Code; seja específico.

### Estrutura do corpo
1. **Título H1** repetindo o tema.
2. Seções H2 curtas, ordenadas por frequência de uso.
3. Listas em vez de parágrafos sempre que possível.
4. Comandos em bloco ```bash``` com a invocação **exata**.
5. Links relativos para ADRs, código e outras instructions quando
   citá-los.

### Estilo de redação
- **Imperativo direto:** "Use `Depends(...)`", "Não capture `Exception`".
- **Sem hedging:** evitar "talvez", "geralmente", "considere".
- **Datar pinos temporais:** `[YYYY-MM-DD]` em decisões que podem
  envelhecer (versões, modelos, providers).
- **pt-BR** no texto; identificadores e comandos em inglês.

---

## Anti-patterns

Não faça:

- ❌ Duplicar conteúdo de `copilot-instructions.md` ou de outra
  instruction. **Linke.**
- ❌ `applyTo: "**"` em instruction de área (use só para meta).
- ❌ Frases longas sem ação concreta ("é importante considerar
  questões de performance"). Substitua por regra acionável.
- ❌ Documentar histórico/decisão dentro da instruction. Isso é
  trabalho de ADR (`docs/adr/`).
- ❌ Adicionar instructions sem ter pelo menos 2 ocorrências reais
  do problema (YAGNI — vale também para regras).

---

## Como adicionar uma nova instruction

1. Confirme que o tema **não cabe** em uma instruction existente.
   Se cabe, edite a existente.
2. Crie `<area>-<topico>.instructions.md` seguindo as convenções
   acima.
3. Adicione a linha no **Índice atual** deste README.
4. Mantenha < 120 linhas. Se passar, divida o escopo.
5. Abra PR; reviewer deve checar:
   - `applyTo` não conflita com outro arquivo.
   - Não há duplicação com `copilot-instructions.md`.
   - Linguagem imperativa, exemplos executáveis.
