# Copilot Instructions — Chatbot de Vigilância em Saúde (RAG)

Trust these instructions. Only fall back to repository-wide search/exploration when the
information here is missing, incomplete, or proven wrong by a command output.

> **Antes de começar a trabalhar:** leia [`.napkin/napkin.md`](../.napkin/napkin.md)
> (runbook curado com armadilhas específicas deste repo) e aplique-o silenciosamente.
> Para regras escopadas por área (backend, RAG services, tests, frontend, docs),
> os arquivos em [`.github/instructions/`](instructions/) são carregados
> automaticamente via `applyTo` glob.
>
> **Visão geral do sistema de IA deste repo:** [`.github/README.md`](README.md)
> — explica estrutura, convenções de naming, layout de arquivos, e como o Copilot consome estes arquivos.

## 1. Repository summary

- **What it is:** RAG chatbot for health surveillance. Users upload PDFs and the assistant
  answers questions grounded only on retrieved chunks, with inline source citations.
- **Languages / runtimes:** Python **3.11** (backend & frontend). No JS/TS code.
- **Frameworks:**
  - Backend: **FastAPI 0.109**, SQLAlchemy 2, Alembic, Pydantic v2, slowapi (rate limit),
    LangChain 0.1, ChromaDB 0.4, OpenAI / Ollama, structlog, pytest, OCR via pytesseract.
  - Frontend: **Streamlit 1.28.1** (pinned — do not bump without an ADR; see
    [docs/adr/0002-streamlit-1.28-stream-fallback.md](../docs/adr/0002-streamlit-1.28-stream-fallback.md)).
- **Orchestration:** Docker Compose (5 services: `backend`, `frontend`, `postgres`,
  `chroma`, `ollama`).
- **Repo size:** small/medium (~2 deployable apps + docs + alembic migrations).
- **Default LLM stack offline:** Ollama `llama3.2:1b` + `EMBEDDING_PROVIDER=hash`.
- **Language of docs/comments/commit messages:** Portuguese (pt-BR). Code identifiers in
  English. Keep this convention.

## 2. Build / run / validate — ALWAYS use Docker Compose

The project is designed to be built and tested **inside containers**. Local Python venvs
work but require Postgres + Chroma running and matching env vars; prefer Docker.

### 2.1 Bootstrap (first time, ~3–6 min cold build)

```bash
cp .env.example .env            # ALWAYS do this before docker compose up
docker compose up -d --build
```

`backend/entrypoint.sh` automatically waits for Postgres + Chroma and runs
`alembic upgrade head`. Do **not** run migrations manually unless the entrypoint failed.

Healthchecks (verify with `docker compose ps`):
- `backend` → `GET http://localhost:8000/api/health`
- `frontend` → `GET http://localhost:8501/_stcore/health`
- `postgres` → `pg_isready` on port **5433** (host) / **5432** (internal)
- `chroma` → port **8001** (host) / **8000** (internal)
- `ollama` → port **11434**. **Note:** the official `ollama/ollama` image has no `curl`,
  so any compose healthcheck using curl will fail — use `ollama list` instead.

To use the local LLM you must pull the model **once**:

```bash
docker exec -it chatbot-ollama ollama pull llama3.2:1b
```

If `OLLAMA_MODEL` is too large for available RAM, generation fails and the app falls back
to extractive answers. Prefer `llama3.2:1b` on dev machines.

### 2.2 Tests (canonical commands)

Backend unit + integration (excludes E2E):

```bash
docker compose run --rm --entrypoint "" \
  -v "$PWD/backend/tests:/app/tests" \
  -v "$PWD/backend/pytest.ini:/app/pytest.ini" \
  -e PYTHONPATH=/app backend pytest -q -m "not e2e"
```

Frontend tests:

```bash
docker compose run --rm --entrypoint "" \
  -v "$PWD/frontend/tests:/app/tests" \
  -e PYTHONPATH=/app frontend sh -c "pip install -q pytest && pytest tests -q"
```

RAG eval smoke (golden set):

```bash
docker compose run --rm --entrypoint "" -e PYTHONPATH=/app backend sh -c \
  "cd /app && python tests/e2e/evaluation/run_local_eval.py"
```

E2E (opt-in locally, runs in CI on `main` pushes / `workflow_dispatch` / PRs labeled
`run-e2e`). Requires the full stack up + the PDF `guia-vigilancia-saude.pdf` at repo
root. See exact command in [README.md](../README.md) "Qualidade" section. To force the E2E
on a PR, add the label `run-e2e`.

### 2.3 Lint / format / type-check

`backend/requirements.txt` ships `black 23.12.1`, `flake8 6.1.0`, `isort 5.13.2`,
`mypy 1.7.1`. There is no pre-configured project file (no `pyproject.toml`, no
`.flake8`). The CI workflow [`.github/workflows/compose-smoke.yml`](workflows/compose-smoke.yml) runs:

```bash
flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics  # blocking
black --check app tests                                              # blocking
mypy app --ignore-missing-imports || true                            # advisory
```

Always run these before opening a PR if you touched Python code:

```bash
docker compose run --rm --entrypoint "" backend sh -c \
  "cd /app && flake8 . --select=E9,F63,F7,F82 && black --check app tests"
```

### 2.4 CI pipelines (replicate locally before pushing)

Dois workflows complementares (sem duplicação de testes desde 2026-04-25):

1. [`.github/workflows/backend-ci-full.yml`](workflows/backend-ci-full.yml) —
   **autoritativo** para qualidade do backend. `concurrency` group cancela runs
   obsoletos. Dois jobs:
   - **`full-test-and-eval`** (sempre): sobe Postgres em `localhost:5432`, instala
     `backend/requirements.txt`, roda **flake8 (bloqueante) + black --check +
     mypy (advisory) + pytest com `--cov=app` + Codecov upload + eval smoke**.
     Env: `EMBEDDING_PROVIDER=hash`, `AUTH_ENABLED=false`,
     `DATABASE_URL=postgresql+psycopg2://chatbot:chatbot@localhost:5432/chatbot`,
     `CHROMADB_HOST=localhost`, `CHROMADB_PORT=8000`. **Sem container Chroma
     real** — código deve tolerar a ausência.
     **Gate de cobertura mínima = 90%**, definido em
     [`backend/.coveragerc`](../backend/.coveragerc) (`[report] fail_under = 90`).
     Para subir o piso, editar SOMENTE o `.coveragerc` (CI e local herdam).
   - **`e2e`** (gateado): `needs: test-and-eval`, `timeout-minutes: 30`. Só
     roda em push para `main`, `workflow_dispatch`, ou PRs com label
     `run-e2e`. Sobe stack completo, faz pull do `llama3.2:1b`, roda
     `pytest tests/e2e -m e2e`. Em failure, dump de logs como artifact
     `e2e-logs-<run_id>` (7 dias). Sempre tear down com `docker compose down -v`.
2. [`.github/workflows/compose-smoke.yml`](workflows/compose-smoke.yml) — **somente** smoke
   do `docker compose up` + healthcheck do backend. Não duplica testes nem
   lint. Existe para detectar regressões de Dockerfile/compose.

To reproduce CI locally without Docker:

```bash
cd backend
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
EMBEDDING_PROVIDER=hash AUTH_ENABLED=false pytest -q --cov=app --cov-report=term-missing
EMBEDDING_PROVIDER=hash PYTHONPATH=. python tests/e2e/evaluation/run_local_eval.py
```

O `.coveragerc` aplica `fail_under = 90` automaticamente — falhar a meta
bloqueia o pipeline.

### 2.5 Common errors & fixes

| Symptom | Cause | Fix |
|---|---|---|
| `connection refused` to Postgres on 5433 | Host port already taken | Stop local PG or change mapping in `docker-compose.yml` |
| `Ollama model not found` | Model not pulled | `docker exec -it chatbot-ollama ollama pull llama3.2:1b` |
| Backend in restart loop | Python syntax error in `app/config.py` typically | `docker logs chatbot-backend --tail 200` and inspect traceback |
| Embeddings nonsensical | `EMBEDDING_PROVIDER=hash` (default) | Set `EMBEDDING_PROVIDER=openai` + `OPENAI_API_KEY` and recreate backend |
| Chroma 500 errors | Corrupted collection volume | `docker compose down -v && docker compose up -d` (destroys data) |
| Tests can't find `app` module | Missing `PYTHONPATH=/app` | Add `-e PYTHONPATH=/app` to `docker compose run` |

## 3. Project layout

Top-level files: `README.md`, `CONTRIBUTING.md`, `docker-compose.yml`, `setup.sh`,
`.env.example`, `rodada2_validacao.py` (one-off validation script — ignore unless asked),
`guia-vigilancia-saude.pdf` (PDF fixture for E2E).

```
backend/
  Dockerfile, entrypoint.sh, requirements.txt, alembic.ini, pytest.ini
  alembic/versions/   # 2 migrations: initial schema + FTS index
  app/
    main.py           # FastAPI app + lifespan + CORS + slowapi
    config.py         # Pydantic Settings (env-driven). All tunables live here.
    db.py, dependencies.py, middleware.py, rate_limit.py, repositories.py, seed_data.py
    api/              # Routers: health.py, documents.py, chat.py
    models/           # database.py (SQLAlchemy), schemas.py (Pydantic)
    services/         # chat_service, rag_service, langgraph_flow, chunking,
                      # embeddings, reranker, source_filter, guardrails, observability
    prompts/          # *.md prompt templates (answer_with_citations, no_context, rewrite_query)
    utils/            # exceptions, logging (structlog), validators
  tests/
    conftest.py, test_api.py, test_config.py
    unit/             # test_guardrails.py, test_source_filter.py
    e2e/              # test_rag_e2e.py (opt-in via RUN_E2E=1)
      evaluation/     # golden_set.json + run_local_eval.py (used by CI/local smoke)
frontend/
  Dockerfile, entrypoint.sh, requirements.txt, streamlit_app.py (entry)
  frontend_app/
    app.py, config.py, state.py
    features/chat.py, features/documents.py
    services/api_client.py
    ui/chat_presenters.py, stream_renderer.py, theme.py
  tests/test_stream_renderer.py
docs/
  ARCHITECTURE.md, DESIGN.md, API.md, DIAGRAMS.md, ROADMAP_IA.md
  adr/0001..0003   # READ before changing retrieval strategy, Streamlit version, or
                   # service-collaborator structure
.github/
  workflows/backend-ci-full.yml, workflows/compose-smoke.yml
  copilot-instructions.md (this file)
```

Notes:
- `uploads/` is a runtime volume; do not commit user PDFs there.
- O runbook curado vive em `.napkin/napkin.md` (não `.claude/napkin.md` como o
  upstream da skill sugere). A skill `napkin` é adaptada para este repo via
  [`.github/instructions/napkin.instructions.md`](instructions/napkin.instructions.md);
  edite o runbook normalmente, mas não toque em `.github/skills/napkin/SKILL.md`.

## 4. Conventions to follow (from CONTRIBUTING.md and ADR 0003)

- Python 3.11, **type hints required on new code**.
- Use `logging`/`structlog`, never `print`.
- SRP/DIP: small collaborators injected via constructor (see `services/rag_service.py`
  and `services/chat_service.py`). Do **not** create god-classes.
- YAGNI: do not add abstractions without a real call site.
- New architectural / retrieval / prompt / model decisions ⇒ add an ADR under
  `docs/adr/` and update `docs/DESIGN.md`.
- Branches: `feat/...`, `fix/...`, `docs/...`. Commit subjects in imperative pt-BR.
- Bump `embedding_version` in `app/config.py` if you change embedding provider/model
  semantics, otherwise stale vectors will return.

## 5. Pre-PR checklist (replicate locally)

> Detalhes completos com comandos em
> [`.github/instructions/workflow-checklist.instructions.md`](instructions/workflow-checklist.instructions.md).

1. `cp .env.example .env` (if missing) and `docker compose up -d --build`.
2. `docker compose run --rm --entrypoint "" backend sh -c "cd /app && flake8 . --select=E9,F63,F7,F82 && black --check app tests"`.
3. Backend tests: command in §2.2.
4. `docker compose run --rm --entrypoint "" -e PYTHONPATH=/app backend sh -c "cd /app && python tests/e2e/evaluation/run_local_eval.py"`.
5. Frontend tests if you touched `frontend/`.
6. If you touched the RAG pipeline (chunking / embeddings / retrieval / prompts / chat
   service / langgraph flow), run the E2E suite locally (§2.2) **or** add the `run-e2e`
   label to the PR so the `e2e` job runs in CI.
7. Update `docs/DESIGN.md` or add an ADR if the change is architectural.
8. Open PR against `main` with the "porquê" in the description.
