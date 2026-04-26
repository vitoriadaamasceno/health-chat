---
applyTo: "docs/**/*.md"
description: Convenções para documentação e ADRs.
---

# Documentação & ADRs

## Quando criar um ADR
Crie um arquivo novo em `docs/adr/NNNN-titulo-curto.md` quando a mudança
afetar:
- Estratégia de retrieval / ranking / re-ranking.
- Provider de embeddings ou modelo de LLM (default).
- Estrutura de prompt-engineering (templates em `app/prompts/`).
- Decomposição de serviços (SRP/DIP) ou contratos de DI.
- Versão pinada de framework crítico (Streamlit, FastAPI, ChromaDB).

## Formato de ADR
Use o template dos ADRs existentes (0001–0003):

```markdown
# N. Título curto e imperativo

- Status: Proposto | Aceito | Substituído por NNNN
- Data: YYYY-MM-DD

## Contexto
## Decisão
## Consequências
## Alternativas consideradas
```

Numeração sequencial. Não reescreva ADR aceito — crie novo com status
"Substituído por" e atualize o antigo apontando para ele.

## Outros docs
- `docs/DESIGN.md` é o overview vivo. Atualize sempre que adicionar ADR.
- `docs/API.md` deve refletir os schemas reais em `app/models/schemas.py`.
- Idioma: **pt-BR** em todos os `.md`.
