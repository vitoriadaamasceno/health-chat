---
applyTo: "**"
description: Checklist obrigatório de finalização — CI/CD, E2E, docs e napkin.
---

# Checklist de finalização — toda mudança

Aplicar **antes de declarar a tarefa concluída**, na ordem abaixo.
Pular um passo só com justificativa explícita ao usuário.

## 1. Rodar a pipeline de CI/CD localmente (paridade com GitHub Actions)
Replica o workflow [`.github/workflows/backend-ci-full.yml`](../workflows/backend-ci-full.yml)
job `full-test-and-eval`:

```bash
# Lint bloqueante
docker compose run --rm --entrypoint "" backend sh -c \
  "cd /app && flake8 . --select=E9,F63,F7,F82 && black --check app tests"

# Unit + integração (com gate de cobertura mínima 90% via .coveragerc)
docker compose run --rm --entrypoint "" \
  -v "$PWD/backend/tests:/app/tests" \
  -v "$PWD/backend/pytest.ini:/app/pytest.ini" \
  -v "$PWD/backend/.coveragerc:/app/.coveragerc" \
  -e PYTHONPATH=/app backend pytest -q -m "not e2e" \
  --cov=app --cov-report=term-missing

# Eval smoke (golden set)
docker compose run --rm --entrypoint "" -e PYTHONPATH=/app backend sh -c \
  "cd /app && python tests/e2e/evaluation/run_local_eval.py"
```

Falhou ⇒ corrigir antes de prosseguir.

## 2. Decidir E2E
Se a mudança tocar **qualquer** dos itens abaixo, o E2E é **obrigatório**:

- `backend/app/services/**`
- `backend/app/prompts/**`
- `backend/app/api/chat.py` ou `backend/app/api/documents.py`
- `backend/app/models/schemas.py` (campos de `ChatRequest`/`ChatResponse`)
- `backend/app/config.py` (qualquer flag de RAG/embedding/LLM)
- `docker-compose.yml` ou `backend/entrypoint.sh`

Como executar:

```bash
docker compose up -d --build
docker exec chatbot-ollama ollama pull llama3.2:1b   # primeira vez
docker compose run --rm --entrypoint "" \
  -v "$PWD/backend/tests:/app/tests" \
  -v "$PWD/backend/pytest.ini:/app/pytest.ini" \
  -v "$PWD/guia-vigilancia-saude.pdf:/app/guia-vigilancia-saude.pdf:ro" \
  -e PYTHONPATH=/app -e RUN_E2E=1 \
  -e BACKEND_URL=http://backend:8000 \
  -e PDF_PATH=/app/guia-vigilancia-saude.pdf \
  backend pytest tests/e2e -m e2e -v
```

Em PR: adicionar a label **`run-e2e`** para acionar o job `e2e` do CI
(gateado por `if:` em `backend-ci-full.yml`).

## 3. Atualizar documentação em `/docs`
Decisões arquiteturais, mudança de retrieval, prompts, modelos ou versões
pinadas ⇒ **novo ADR** em `docs/adr/NNNN-titulo.md` + atualizar
`docs/DESIGN.md`. Schemas mudaram ⇒ atualizar `docs/API.md`. Fluxos
visuais ⇒ `docs/DIAGRAMS.md`. Regras detalhadas em
[docs-adr.instructions.md](docs-adr.instructions.md).

## 4. Atualizar a napkin
Se aprendeu algo **reutilizável** durante a mudança (armadilha,
comportamento surpreendente, comando não-óbvio que funcionou),
registrar em [`.napkin/napkin.md`](../../.napkin/napkin.md) seguindo o
formato `[YYYY-MM-DD]` + título + linha `Do instead:`. Reordenar por
importância e respeitar limite de 10 itens por categoria. Detalhes em
[napkin.instructions.md](napkin.instructions.md).

## 5. Confirmar workflows verdes
Ao abrir/atualizar PR, conferir que **ambos** workflows passam:

- [`backend-ci-full.yml`](../workflows/backend-ci-full.yml) — `full-test-and-eval` sempre,
  `e2e` quando aplicável (label `run-e2e`).
- [`compose-smoke.yml`](../workflows/compose-smoke.yml) — flake8 + black + mypy + coverage +
  compose smoke.

Falhou no CI mas passou local ⇒ baixar o artifact `e2e-logs-<run_id>`
(se for o job `e2e`) e diagnosticar antes de re-tentar.
