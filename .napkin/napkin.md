# Napkin Runbook — chatbot RAG (Vigilância em Saúde)

## Curation Rules
- Reordenar por importância a cada leitura.
- Manter apenas itens recorrentes e de alto sinal.
- Máximo de 10 itens por categoria.
- Toda entrada: `[YYYY-MM-DD]` + título + linha `Do instead:`.

## Execution & Validation (Highest Priority)
1. **[2026-05-03] Ollama removido de CI; manter local-only (FinOps)**
   Do instead: use `docker compose -f docker-compose.yml -f docker-compose-ci.yml up` em CI; `docker-compose-ci.yml` sobrescreve `enabled: false` para Ollama. Localmente, `docker compose up` inclui Ollama normalmente. Razão: Ollama consome ~1.3 GB + 10-15 min/run; CI valida compose com Postgres+Chroma+Backend+Frontend sem necessidade de LLM. E2E com Ollama roda local-only (`RUN_E2E=1`).
2. **[2026-05-03] Frontend deve validar cobertura 100% com `pytest-cov` explícito**
   Do instead: no container frontend, execute `pip install -q pytest pytest-cov && PYTHONPATH=/app pytest tests -q --cov=frontend_app --cov-report=term-missing --cov-fail-under=100`; sem `pytest-cov`, o gate de cobertura não roda.
3. **[2026-04-25] Cobertura mínima 90% — gate centralizado em `backend/.coveragerc`**
   Do instead: rodar com `--cov=app` (qualquer invocação herda `fail_under = 90` do `.coveragerc`). Para subir o piso, editar **somente** `backend/.coveragerc` (CI e local lêem o mesmo arquivo). Não duplicar `--cov-fail-under` em workflow.
4. **[2026-05-03] Workflow principal deve ser gateado por paths para economizar CI**
   Do instead: usar um job `changes` com `dorny/paths-filter` e condicionar jobs de backend/frontend por área alterada; manter `workflow_dispatch` como override para rodar tudo manualmente.
5. **[2026-04-25] Workflow autoritativo de testes backend é `backend-ci-full.yml`; `compose-smoke.yml` cobre stack + smoke frontend**
   Do instead: lint + pytest + cov + eval backend ficam em `backend-ci-full.yml`; `compose-smoke.yml` valida `docker compose up`, health do backend e smoke E2E do frontend, sem duplicar suíte backend.
6. **[2026-05-02] Runner real do eval local está em `backend/tests/e2e/evaluation/run_local_eval.py`**
   Do instead: no container backend, execute `cd /app && PYTHONPATH=/app python tests/e2e/evaluation/run_local_eval.py`; o comando `python -m evaluation.run_local_eval` falha se o pacote `evaluation/` não estiver presente na imagem.
7. **[2026-04-25] Não redefinir fixture `event_loop` em `tests/conftest.py`**
   Do instead: deixar a fixture default do pytest-asyncio (function-scoped). Uma `event_loop` session-scoped fecha o loop após o 1º arquivo e dispara cascata `RuntimeError: Event loop is closed` (49 falhas falsas).
8. **[2026-04-25] Sempre rodar testes/lint via Docker compose, não venv local**
   Do instead: `docker compose run --rm --entrypoint "" -v "$PWD/backend/tests:/app/tests" -v "$PWD/backend/pytest.ini:/app/pytest.ini" -v "$PWD/backend/.coveragerc:/app/.coveragerc" -e PYTHONPATH=/app backend pytest -q -m "not e2e" --cov=app --cov-report=term-missing`.
9. **[2026-04-25] Antes de qualquer `docker compose up`, garantir `.env`**
   Do instead: `[ -f .env ] || cp .env.example .env` e só então `docker compose up -d --build`.
10. **[2026-04-25] Formatar `.py`: ordem é `isort` → `black` E sempre montar volumes do host**
    Do instead: `docker compose run --rm --entrypoint "" -v "$PWD/backend/app:/app/app" -v "$PWD/backend/tests:/app/tests" backend sh -c "cd /app && isort app tests && black app tests"`. Sem os mounts, o reformat fica no container efêmero e o `black --check` local mente "verde". `isort` antes de `black`. Versão pinada `black==23.12.1`; não criar `pyproject.toml`/`.flake8` sem ADR.
11. **[2026-04-25] Lint bloqueante do CI usa subset de flake8 + black --check**

## RAG Pipeline Guardrails
1. **[2026-04-25] Mudou provider/modelo/dimensão de embedding ⇒ bump `embedding_version`**
   Do instead: editar `embedding_version` em `backend/app/config.py` para invalidar a coleção antiga do Chroma (nome inclui a versão).
2. **[2026-04-25] Não remover nenhuma das 3 fontes do retrieval híbrido sem ADR**
   Do instead: vetorial (Chroma) + FTS Postgres + fallback lexical permanecem; reranking via RRF + `SourceFilter` (ver ADR 0001).
3. **[2026-04-25] Prompts ficam em `backend/app/prompts/*.md`, não hardcoded**
   Do instead: editar o template `.md`; o `_load_prompt(name)` lê em runtime.
4. **[2026-04-25] Resposta "Evidência insuficiente" é canônica**
   Do instead: não suprima a string — `Guardrails.is_insufficient_evidence` depende dela para limpar `sources`.

## Test Stability & Patterns
1. **[2026-04-25] CI runner sem container backend ⇒ rodar `alembic upgrade head` antes de `pytest`**
   Do instead: nos workflows que sobem só Postgres como service (não o stack Docker), adicionar passo `alembic upgrade head` antes de `pytest -q`; sem isso, `relation "documents" does not exist`.
2. **[2026-05-03] Testes com Ollama (E2E, eval, LLM-dependent) rodam SEMPRE localmente, NUNCA em CI**
   Do instead: no seu laptop/dev machine, execute `COMPOSE_PROFILES=dev docker compose up -d && docker exec chatbot-ollama ollama pull llama3.2:1b` e depois `RUN_E2E=1 pytest tests/e2e -m e2e -v`. GitHub Actions CI roda SÓ testes unitários/integração (sem Ollama). Razão: Ollama profile=dev garante portabilidade, CI economiza 10-15 min/run + 1.3 GB.
3. **[2026-04-25] E2E é opt-in; CI roda só em push `main` / dispatch / PR com label `run-e2e`**
   Do instead: tocou pipeline RAG ⇒ adicione a label `run-e2e` no PR ou rode local com `RUN_E2E=1`.
4. **[2026-05-02] E2E já gera PDF fallback quando o fixture padrão está ausente/ruim**
   Do instead: se `backend/protocolo_febre_alta_teste.pdf` estiver vazio ou o PDF da raiz não existir, rode o E2E sem forçar `PDF_PATH`; `tests/e2e/test_rag_e2e.py` cria um PDF mínimo em `/tmp/e2e_reference_min.pdf`.
5. **[2026-04-25] CI não tem container Chroma — código deve degradar**
   Do instead: novos call-sites de Chroma usam try/except + log.warning + fallback DB-only (já implementado no `RAGService.__init__`).
6. **[2026-04-25] Fixtures reutilizáveis ficam em `backend/tests/conftest.py`**
   Do instead: use `sample_chunks`, `sample_query`, `sample_document_metadata` em vez de redefinir.

## Shell & Command Reliability
1. **[2026-05-03] Healthcheck não pode depender de validação externa lenta (OpenAI) a cada chamada**
   Do instead: usar timeout curto + cache (TTL) na validação do provider externo dentro de `/api/health`; sem isso o `curl` do compose estoura timeout e marca backend como `unhealthy` mesmo com app funcional.
2. **[2026-04-25] Postgres compose expõe 5433 no host, 5432 dentro da rede**
   Do instead: do host use `localhost:5433`; do container backend use `postgres:5432`.
3. **[2026-04-25] Imagem `ollama/ollama` não tem `curl` — healthcheck via `ollama list`**
   Do instead: para verificar liveness use `docker exec chatbot-ollama ollama list`.
4. **[2026-04-25] Modelo Ollama precisa pull explícito na primeira execução**
   Do instead: `docker exec -it chatbot-ollama ollama pull llama3.2:1b` (modelo leve para dev).
5. **[2026-04-25] Backend em restart loop ⇒ quase sempre é syntax error em `app/config.py`**
   Do instead: `docker logs chatbot-backend --tail 200` e inspecionar traceback.

## User Directives
1. **[2026-05-03] CI/CD FinOps — remover dependências desnecessárias de CI que não agregam valor**
   Do instead: Ollama (1.3 GB + 10-15 min) foi removido de `compose-smoke.yml`; CI valida stack com Postgres+Chroma+Backend+Frontend apenas (real validation sem overhead de LLM). E2E local com Ollama roda sob `RUN_E2E=1` (opt-in). Outras otimizações: `concurrency` cancela runs obsoletas, `paths-filter` evita jobs desnecessários.
2. **[2026-04-25] Antes de finalizar qualquer mudança: rodar CI/CD local + decidir E2E + atualizar /docs + atualizar napkin**
   Do instead: seguir [`.github/instructions/workflow-checklist.instructions.md`](../.github/instructions/workflow-checklist.instructions.md) na ordem (lint+pytest+eval ⇒ E2E se tocou RAG/API/compose ⇒ ADR/DESIGN ⇒ napkin ⇒ workflows verdes).
3. **[2026-04-25] Documentação, comentários e mensagens de commit em pt-BR**
   Do instead: identificadores de código em inglês; tudo o mais em português brasileiro.
4. **[2026-04-25] Aplicar boas práticas CI/CD ao mexer em workflows**
   Do instead: usar `concurrency` cancelável, `timeout-minutes`, jobs gateados por evento/label, coleta de artifacts em `failure()`, teardown em `always()`.
