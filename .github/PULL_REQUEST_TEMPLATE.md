<!-- Idioma: pt-BR. Ver .github/copilot-instructions.md §5 e
.github/instructions/workflow-checklist.instructions.md -->

## Porquê
<!-- Contexto / problema que motivou a mudança. NÃO descreva o "como"; isso o diff já mostra. -->

## O que mudou
<!-- Bullets curtos. Destaque mudanças arquiteturais. -->
-

## Impacto
<!-- Endpoints, schemas, prompts, embeddings, migrações. Se nenhum, escreva "nenhum". -->
-

## Checklist (Pre-PR — §5 do copilot-instructions.md)
- [ ] `cp .env.example .env` aplicado e `docker compose up -d --build` ok
- [ ] Lint bloqueante: `flake8 . --select=E9,F63,F7,F82 && black --check app tests`
- [ ] Backend: `pytest -q -m "not e2e"` (cobertura ≥ 90% via `.coveragerc`)
- [ ] Eval smoke: `docker compose run --rm --entrypoint "" -e PYTHONPATH=/app backend sh -c "cd /app && python tests/e2e/evaluation/run_local_eval.py"`
- [ ] Frontend tests (se tocou `frontend/`)
- [ ] E2E rodado local **ou** label `run-e2e` adicionada (se tocou pipeline RAG)
- [ ] ADR criado/atualizado em `docs/adr/` (se mudança arquitetural)
- [ ] `embedding_version` bumpado em `app/config.py` (se mudou semântica de embeddings)
- [ ] `docs/DESIGN.md` atualizado (se aplicável)

## ADR / Issue relacionados
<!-- Ex.: docs/adr/0001-..., closes #123 -->
