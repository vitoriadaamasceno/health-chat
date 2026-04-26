---
applyTo: "backend/**/*.py"
description: Padrões obrigatórios para o backend FastAPI (Python 3.11).
---

# Backend Python — padrões obrigatórios

## Estilo & qualidade
- Python **3.11**, type hints obrigatórios em código novo (parâmetros e retorno).
- Formatação **black** (linha 88) e checagem **flake8** com `--select=E9,F63,F7,F82`
  (CI bloqueia). Rode antes do PR (ver §2.3 do `copilot-instructions.md`).
- Imports ordenados (isort, perfil padrão). Não misture `from x import *`.
- Nunca use `print` — use `app.utils.logging.get_logger(__name__)` (structlog).
- Não capture `Exception` genérico sem motivo. Quando precisar (ex.: clientes
  externos como ChromaDB que lançam tipos amplos), adicione `# noqa: BLE001`
  com comentário explicando.

## FastAPI
- Endpoints novos vão em `backend/app/api/<router>.py` e são registrados em
  `app.main`. Mantenha o router fino: parsing/validação na camada API,
  orquestração no service.
- Sempre injete dependências via `Depends(...)` (`get_db`, `get_rag_service`,
  `get_optional_current_user`). **Não** instancie `Session`/`RAGService`
  manualmente em handlers.
- Aplique `@limiter.limit(...)` em endpoints que disparam I/O caro (chat,
  upload). Limites configuráveis em `app.config.settings.*_rate_limit_per_minute`.
- Schemas Pydantic v2 ficam em `app/models/schemas.py`. Não exponha modelos
  SQLAlchemy diretamente na resposta.

## Configuração
- Toda nova flag/tunable vai em `app.config.Settings` com default seguro e
  é lida via `from app.config import settings`. Não leia `os.environ`
  espalhado pelo código.
- Se mudar semântica de embeddings (provider, modelo, dimensão), **bumpe
  `embedding_version`** em `Settings` para invalidar coleções antigas no Chroma.

## Banco de dados
- Mudança de schema ⇒ nova revisão Alembic em `backend/alembic/versions/`.
  O `entrypoint.sh` roda `alembic upgrade head` automaticamente no boot —
  não execute migrações manualmente em código.
- Use `Session` injetada (`Depends(get_db)`); não abra sessões ad hoc.

## Erros & exceções
- Lance exceções de domínio definidas em `app.utils.exceptions`
  (`FileSizeExceededError`, `InvalidFileTypeError`, `DocumentProcessingError`).
  O middleware em `app.middleware.register_exception_handlers` traduz
  para HTTP. Não lance `HTTPException` direto se já existir uma exceção
  de domínio adequada.

## YAGNI / SRP
- Não introduza Protocol/abstração sem segundo call-site real (ADR 0003).
- Evite god-classes em `services/`. Prefira colaboradores pequenos
  injetados via construtor (ver `ChatService(rag_service, guardrails,
  source_filter)`).
