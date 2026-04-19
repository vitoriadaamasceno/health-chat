# Chatbot RAG - Documentação Técnica

## 📋 Visão Geral

Este é um **Chatbot inteligente de Vigilância em Saúde** baseado em RAG (Retrieval-Augmented Generation). 

### Problema que Resolve
- Profissionais de saúde precisam consultar rapidamente documentos oficiais
- Cidadãos têm dúvidas sobre sintomas e orientações de saúde
- Repostas precisam ser baseadas **exclusivamente** em documentos validados
- Rastreabilidade das fontes é essencial

---

## 🏗️ Arquitetura

```
┌─────────────────────────────────────────────────────┐
│                    Frontend Streamlit               │
│  (Chat UI, Upload, Gerenciamento de Documentos)    │
└──────────────────┬──────────────────────────────────┘
                   │ HTTP
┌──────────────────▼──────────────────────────────────┐
│                 FastAPI Backend                     │
│  ┌────────────────────────────────────────────┐   │
│  │          Document API Endpoints             │   │
│  │  POST /upload, GET /list, DELETE /delete   │   │
│  └────────────────────────────────────────────┘   │
│  ┌────────────────────────────────────────────┐   │
│  │           Chat API Endpoints                │   │
│  │  POST /chat, GET /conversations             │   │
│  └────────────────────────────────────────────┘   │
│  ┌────────────────────────────────────────────┐   │
│  │      RAG Service Core Logic                 │   │
│  │  - Chunking & Embedding                     │   │
│  │  - Vector Search                            │   │
│  │  - LLM Response Generation                  │   │
│  └────────────────────────────────────────────┘   │
└──────────────────┬──────────────────────────────────┘
     │             │             │
     ▼             ▼             ▼
  ┌─────┐    ┌──────────┐    ┌────────┐
  │ SQL │    │ ChromaDB │    │ OpenAI/│
  │ DB  │    │(Vector DB)    │ Ollama │
  └─────┘    └──────────┘    └────────┘
```

---

## 🚀 Quick Start

### 1. Clonar e Clonar Repositório
```bash
cd /Users/lucas.vasconcelos/Documents/Projetos/chatbot
git init
git add .
git commit -m "Initial project setup"
```

### 2. Configurar Variáveis de Ambiente
```bash
cp .env.example .env
# Editar .env e adicionar chaves de API (OpenAI, etc)
```

### 3. Iniciar com Docker
```bash
docker-compose up -d
```

ou **Localmente** (sem Docker):

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend (novo terminal)
cd frontend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

### 4. Acessar
- **Frontend**: http://localhost:8501
- **Backend**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

---

## 📁 Estrutura do Projeto

```
chatbot/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── health.py          # Health check endpoints
│   │   │   ├── documents.py       # Document upload/management
│   │   │   └── chat.py            # Chat endpoints
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── schemas.py         # Pydantic models (API contracts)
│   │   │   └── database.py        # SQLAlchemy ORM models
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   └── rag_service.py     # RAG core logic
│   │   ├── utils/
│   │   │   └── __init__.py
│   │   ├── __init__.py
│   │   ├── config.py              # Environment configuration
│   │   └── main.py                # FastAPI app entry point
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── streamlit_app.py           # Main Streamlit app
│   ├── Dockerfile
│   └── requirements.txt
│
├── docs/
│   ├── API.md                     # API documentation
│   ├── ARCHITECTURE.md            # Architecture details
│   └── DEPLOYMENT.md              # Deployment guide
│
├── docker-compose.yml
├── .env.example
├── instrucoes_backend.md          # Original requirements
└── README.md
```

---

## 🔄 Fluxo de uma Requisição de Chat

### 1️⃣ Upload de Documento
```
User selects PDF → Frontend sends to /documents/upload
                → Backend extracts text with PyMuPDF
                → Splits into chunks (500 tokens, 100 overlap)
                → Generates embeddings (OpenAI/Ollama)
                → Stores in ChromaDB + metadata in PostgreSQL
                → Returns document_id
```

### 2️⃣ User asks a Question
```
User types message → Frontend sends to /chat
                  → Backend generates embedding for query
                  → Searches ChromaDB (top_k=5)
                  → Retrieves relevant chunks + sources
                  → Formats RAG prompt:
                     "Context: [retrieved chunks]
                      Question: [user query]
                      Answer:"
                  → Calls LLM (temperature=0)
                  → Extracts sources from chunks
                  → Returns response + sources
                  → Frontend displays with citations
```

### 3️⃣ Storage in Conversation History
```
Response →stores in DB:
- Message role, content, timestamp
- Source references (document, page, snippet, score)
- Processing time
→ User can review conversation history
```

---

## 🔐 Segurança (RNF06)

- [ ] API keys in `.env` (never commit)
- [ ] Database encryption at rest (PostgreSQL pgcrypto)
- [ ] HTTPS in production
- [ ] Input validation (file type, size)
- [ ] Rate limiting per user
- [ ] JWT authentication (pending)

---

## 📊 Requisitos de Desempenho (RNF01)

Target: **< 10 segundos** por resposta

Breakdown (teórico):
- Embedding geração: ~500ms
- Vector search: ~200ms
- LLM inference: ~5000ms
- Data retrieval/formatting: ~1000ms
- **Total: ~6.7 segundos** ✅

Otimizações possíveis:
- Cache de embeddings
- Batch processing
- Async operations
- Model quantization

---

## 🧪 Testes

```bash
# Run all tests
pytest backend/tests -v

# Run with coverage
pytest backend/tests --cov=app --cov-report=html

# Run specific test
pytest backend/tests/test_rag_service.py -v
```

---

## 📝 Próximos Passos (MVP)

### Fase 1: Core RAG (1-2 sprints)
- [x] Project structure
- [ ] Database setup & migrations
- [ ] PDF processing (PyMuPDF)
- [ ] ChromaDB integration
- [ ] Basic embeddings (OpenAI)
- [ ] Vector search

### Fase 2: LLM Integration (1 sprint)
- [ ] OpenAI/Ollama connection
- [ ] Prompt engineering
- [ ] Response formatting with sources
- [ ] Anti-hallucination mechanisms

### Fase 3: UI & Polish (1 sprint)
- [ ] Streamlit UI refinement
- [ ] Conversation history UI
- [ ] Error handling
- [ ] Loading states

### Fase 4: Testing & DevOps (1 sprint)
- [ ] Unit tests
- [ ] Integration tests
- [ ] Load testing
- [ ] CI/CD pipeline
- [ ] Docker optimization

---

## 🆘 Troubleshooting

### Docker containers not starting?
```bash
docker-compose logs -f backend
docker-compose logs -f chroma
```

### ChromaDB connection error?
- Verify ChromaDB is running: `curl http://localhost:8000/healthz`
- Check ChromaDB logs: `docker logs chatbot-chroma`

### OpenAI API key issues?
- Verify in `.env`: `OPENAI_API_KEY=sk-...`
- Test: `python -c "import openai; print(openai.__version__)"`

### Slow responses?
- Check database query performance
- Monitor vector search times
- Profile LLM inference time

---

## 📚 Referências

- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [Streamlit Docs](https://docs.streamlit.io/)
- [LangChain RAG](https://docs.langchain.com/use_cases/question_answering)
- [ChromaDB](https://docs.trychroma.com/)
- [SQLAlchemy](https://docs.sqlalchemy.org/)

---

## 📄 Licença

[Definir após escolher licença do projeto]

