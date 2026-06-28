# Contribuindo

Obrigado por contribuir! Este guia descreve o fluxo mínimo para evoluir
o backend (FastAPI) e o frontend (Streamlit) deste chatbot RAG.

## Stack

- Backend: FastAPI, SQLAlchemy, ChromaDB, Postgres FTS, Ollama, OpenAI.
- Frontend: Streamlit 1.28.x.
- Orquestração: Docker Compose.

## Subindo o ambiente

```bash
docker compose up -d --build
```

O bootstrap do banco não cria usuários padrão. Se precisar inicializar as tabelas manualmente, rode:

    docker compose exec backend alembic upgrade head

> Para habilitar Ollama via Docker, suba também o compose extra:
> `docker compose -f docker-compose.yml -f docker-compose-extra.yaml up -d`

Serviços expostos:

- Backend: <http://localhost:8000>
- Frontend: <http://localhost:8501>
- Postgres: `localhost:5433`
- ChromaDB: <http://localhost:8001>
- Ollama: <http://localhost:11434>

## Padrões de código

- Python 3.11, type hints obrigatórios em código novo.
- SRP/DIP: prefira colaboradores pequenos injetados via construtor (ver
  `docs/adr/0003-extracted-collaborators-srp.md`).
- Não introduzir abstrações sem caso de uso real (YAGNI).
- Logs em `logging`, nunca `print`.
- Mensagens de commit no imperativo; PR descreve o "porquê".

## Rodando testes

### Backend (unit + integração leve)

```bash
docker compose run --rm --entrypoint "" \
  -v "$PWD/backend/tests:/app/tests" \
  -v "$PWD/backend/pytest.ini:/app/pytest.ini" \
  -e PYTHONPATH=/app backend pytest -q -m "not e2e"
```

### Frontend

```bash
docker compose run --rm --entrypoint "" \
  -v "$PWD/frontend/tests:/app/tests" \
  -e PYTHONPATH=/app frontend sh -c "pip install -q pytest && pytest tests -q"
```

### E2E (RAG real)

Requer a stack rodando (`docker compose up -d`) e o PDF
`guia-vigilancia-saude.pdf` na raiz do repositório.

```bash
docker compose run --rm --entrypoint "" \
  -v "$PWD/backend/tests:/app/tests" \
  -v "$PWD/backend/pytest.ini:/app/pytest.ini" \
  -v "$PWD/guia-vigilancia-saude.pdf:/app/guia-vigilancia-saude.pdf:ro" \
  -e PYTHONPATH=/app -e RUN_E2E=1 \
  -e BACKEND_URL=http://backend:8000 \
  -e PDF_PATH=/app/guia-vigilancia-saude.pdf \
  backend pytest tests/e2e -m e2e -v
```

## Documentação

- ADRs em `docs/adr/`. Crie um novo arquivo para qualquer decisão de
  arquitetura, retrieval, prompt ou modelo.
- `docs/DESIGN.md` mantém a visão geral atualizada.

## Fluxo de PR

1. Branch a partir de `main`: `feat/...`, `fix/...`, `docs/...`.
2. Rode os testes (unit obrigatório; E2E quando tocar pipeline RAG).
3. Atualize `docs/DESIGN.md` ou um ADR se a mudança for arquitetural.
4. Abra o PR com checklist preenchido.
