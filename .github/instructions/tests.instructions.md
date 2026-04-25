---
applyTo: "**/tests/**/*.py"
description: Convenções de testes (pytest) para backend e frontend.
---

# Testes — convenções

## Estrutura
- `backend/tests/unit/` — puro, sem I/O, sem rede, sem container.
- `backend/tests/` (raiz) — integração leve (FastAPI TestClient + sqlite
  in-memory ou Postgres do compose).
- `backend/tests/e2e/` — opt-in, marcador `@pytest.mark.e2e`, requer stack
  Docker viva. **Skip automático** se `RUN_E2E` não estiver setado.
- `frontend/tests/` — testes do Streamlit (renderização, presenters).

## Padrões pytest
- Use fixtures de `backend/tests/conftest.py` (`sample_chunks`,
  `sample_query`, etc.) em vez de redefinir dados.
- Marcadores válidos estão em `backend/pytest.ini`. Sempre marque E2E com
  `pytestmark = pytest.mark.e2e` no módulo.
- Mock dependências externas (OpenAI, Ollama, Chroma) em testes unit.
  Para integração, use os colaboradores reais com fakes injetados via
  construtor (DI já existe no `ChatService` / `RAGService`).
- Asserções específicas: prefira checar campos do schema Pydantic em vez
  de fazer `assert "x" in str(response)`.

## Comandos canônicos
Sempre executar dentro do container para paridade com CI (ver §2.2 do
`copilot-instructions.md`):

```bash
# unit + integração
docker compose run --rm --entrypoint "" \
  -v "$PWD/backend/tests:/app/tests" \
  -v "$PWD/backend/pytest.ini:/app/pytest.ini" \
  -e PYTHONPATH=/app backend pytest -q -m "not e2e"
```

## Quando adicionar teste E2E
- Tocou em qualquer arquivo de `backend/app/services/` ou `backend/app/prompts/`.
- Mudou schema do `ChatRequest`/`ChatResponse`.
- Mudou `chunking.py` ou `embeddings.py`.
Nestes casos, rode o E2E local **ou** adicione label `run-e2e` no PR.

## O que NÃO fazer
- Não use `time.sleep` em testes unit. Para retries em E2E, use loop com
  deadline (ver `backend_ready` em `tests/e2e/test_rag_e2e.py`).
- Não escreva em `uploads/` real — use `tmp_path` do pytest.
- Não dependa de ordem entre testes; cada teste deve ser independente.
