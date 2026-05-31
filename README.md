# 🏥 Chatbot de Vigilância em Saúde (RAG)

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/fastapi-0.109.0-green.svg)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/streamlit-1.28.1-red.svg)](https://streamlit.io/)
[![Docker](https://img.shields.io/badge/docker-compose-blue.svg)](https://www.docker.com/)

Um assistente inteligente de saúde baseado em **Retrieval-Augmented Generation (RAG)** que permite profissionais de saúde e cidadãos fazerem upload de documentos oficiais e receberem respostas baseadas exclusivamente nesse conteúdo.

---

## ✨ Recursos

- 📄 **Upload de Documentos**: Suporte para PDFs de até 50MB
- 🔍 **Busca Semântica**: Encontra trechos relevantes usando embeddings
- 🤖 **Resposta Inteligente**: Gera respostas baseadas em RAG com fontes citadas
- 💬 **Chat Interativo**: Interface user-friendly com histórico de conversas
- 🔒 **Segurança**: Criptografia, autenticação JWT (futuro), rate limiting
- 🦙 **LLM Flexível**: Suporta tanto OpenAI quanto Ollama (local)
- 📊 **Observabilidade**: Logs estruturados e métricas de performance
- ⚡ **Rápido**: Respostas em < 10 segundos
- 🐳 **Dockerizado**: Tudo pronto para rodar com `docker-compose up`

---

## 🧰 Pré-requisitos

- **Docker Desktop 24+** com `docker compose` v2 (modo recomendado).
- **Git** para clonar o repositório.
- **Make / curl / jq** opcionais para os smoke tests do `setup.sh`.
- (Apenas para execução fora do Docker) **Python 3.11**, **PostgreSQL 16**, **ChromaDB** e, opcionalmente, **Ollama**.

> O backend usa por padrão **Ollama (`llama3.2:1b`) + provider de embeddings `hash`** para rodar 100% offline. Para qualidade de produção, configure `OPENAI_API_KEY` e `EMBEDDING_PROVIDER=openai` no `.env`.

---

## 🚀 Rodando localmente com Docker (recomendado)

### 1. Clonar e configurar o `.env`

```bash
git clone <repo-url> chatbot
cd chatbot
cp .env.example .env
# Edite o .env conforme necessário (ex.: OPENAI_API_KEY, USE_OLLAMA, EMBEDDING_PROVIDER)
```

### 2. Subir a stack completa

Via script automatizado (faz build + up + smoke check):

```bash
chmod +x setup.sh
./setup.sh
```

Ou manualmente:

```bash
docker compose up -d --build
```

A stack levanta cinco serviços:

| Serviço    | Porta host | Descrição                                   |
|------------|------------|---------------------------------------------|
| `frontend` | 8501       | UI Streamlit                                |
| `backend`  | 8000       | API FastAPI (`/docs`, `/api/health`)        |
| `postgres` | 5433       | Banco relacional (conversas, documentos)    |
| `chroma`   | 8001       | Vector store (porta interna 8000)           |
| `ollama`   | 11434      | LLM local (modelo precisa ser baixado)      |

### 3. Baixar o modelo do Ollama (apenas na primeira execução)

```bash
docker exec -it chatbot-ollama ollama pull llama3.2:1b
```

Para usar OpenAI em vez do Ollama, defina no `.env`:

```bash
USE_OLLAMA=false
OPENAI_API_KEY=sk-...
EMBEDDING_PROVIDER=openai
```

E recrie o backend: `docker compose up -d --force-recreate backend`.

### 4. Rodar migrations e seed (executados automaticamente pelo `entrypoint.sh`)

O entrypoint do backend já roda `alembic upgrade head` no boot. Para forçar manualmente:

```bash
docker compose exec backend alembic upgrade head
```

### 5. Acessar a aplicação

- **Frontend Streamlit**: http://localhost:8501
- **Swagger / OpenAPI**: http://localhost:8000/docs
- **Healthcheck**: http://localhost:8000/api/health
- **ChromaDB heartbeat**: http://localhost:8001/api/v1/heartbeat

### 6. Comandos úteis

```bash
# Logs
docker compose logs -f backend
docker compose logs -f frontend

# Rodar testes do backend
docker compose run --rm --entrypoint "" backend pytest -q

# Avaliação local (golden set)
docker compose run --rm --entrypoint "" -e PYTHONPATH=/app backend sh -c \
  "cd /app && python tests/e2e/evaluation/run_local_eval.py"

# Acessar shell do container
docker compose exec backend bash

# Derrubar tudo (mantendo volumes)
docker compose down

# Derrubar e limpar dados (Postgres + Chroma + uploads)
docker compose down -v
```

---

## 🐍 Execução fora do Docker (avançado)

Use apenas se precisar debugar sem container. É necessário ter Postgres e ChromaDB rodando localmente (pode subir só esses dois via Docker).

```bash
# 1. Subir somente as dependências
docker compose up -d postgres chroma ollama

# 2. Backend
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql://chatbot_user:chatbot_pass@localhost:5433/chatbot_db
export CHROMADB_HOST=localhost
export CHROMADB_PORT=8001
export OLLAMA_BASE_URL=http://localhost:11434
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 3. Frontend (em outro terminal)
cd frontend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export BACKEND_URL=http://localhost:8000
streamlit run streamlit_app.py
```

---

## 🧪 Qualidade

- **Testes unitários (backend)**:

  ```bash
  docker compose run --rm --entrypoint "" \
    -v "$PWD/backend/tests:/app/tests" \
    -v "$PWD/backend/pytest.ini:/app/pytest.ini" \
    -e PYTHONPATH=/app backend pytest -q -m "not e2e"
  ```

- **Testes unitários (frontend)**:

  ```bash
  docker compose run --rm --entrypoint "" \
    -v "$PWD/frontend/tests:/app/tests" \
    -e PYTHONPATH=/app frontend sh -c "pip install -q pytest && pytest tests -q"
  ```
- **Avaliação RAG (smoke)**: `docker compose run --rm --entrypoint "" -e PYTHONPATH=/app backend sh -c "cd /app && python tests/e2e/evaluation/run_local_eval.py"`
- **Teste E2E do RAG (opt-in)**: requer a stack no ar e o PDF `guia-vigilancia-saude.pdf` na raiz. Executa upload + pergunta + validação da resposta:

  ```bash
  docker compose up -d backend chroma postgres ollama
  docker compose run --rm --entrypoint "" \
    -v "$PWD/backend/tests:/app/tests" \
    -v "$PWD/backend/pytest.ini:/app/pytest.ini" \
    -v "$PWD/guia-vigilancia-saude.pdf:/app/guia-vigilancia-saude.pdf:ro" \
    -e PYTHONPATH=/app -e RUN_E2E=1 \
    -e BACKEND_URL=http://backend:8000 \
    -e PDF_PATH=/app/guia-vigilancia-saude.pdf \
    backend pytest tests/e2e -m e2e -v
  ```

  O teste sobe o PDF (se ainda não estiver indexado), pergunta o CID-10 da sífilis congênita e valida que a resposta contém `A50` com fontes citadas.

- **CI**: pipeline GitHub Actions em [.github/workflows/backend-ci-full.yml](.github/workflows/backend-ci-full.yml) executa `pytest` + avaliação a cada push/PR. O E2E é opt-in e não roda no CI por padrão.

---

## 🛠 Troubleshooting

| Sintoma | Causa provável | Solução |
|---------|----------------|---------|
| `connection refused` para Postgres | Porta 5433 ocupada | Ajuste o mapping em `docker-compose.yml` ou pare o serviço local |
| Frontend não carrega | Backend ainda subindo | Aguarde healthcheck: `docker compose ps` |
| `Ollama model not found` | Modelo não baixado | `docker exec -it chatbot-ollama ollama pull llama3.2:1b` |
| Embeddings de baixa qualidade | Provider `hash` ativo | Configure `EMBEDDING_PROVIDER=openai` ou `=ollama` no `.env` |
| `chroma` retorna 500 | Coleção corrompida | `docker compose down -v && docker compose up -d` |

---

## 📊 Diagramas & Documentação

- [📐 Diagramas de Arquitetura e Fluxos](docs/DIAGRAMS.md)
- [📘 Guia de Arquitetura](docs/ARCHITECTURE.md)
- [� Design Document (camadas, decisões, testes)](docs/DESIGN.md)
- [�🔌 Especificação de APIs](docs/API.md)
- [🗺️ Roadmap de IA](docs/ROADMAP_IA.md)
