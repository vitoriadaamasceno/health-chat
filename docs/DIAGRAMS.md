# 📊 Diagramas - Chatbot RAG

## 1️⃣ Arquitetura do Sistema

```
┌─────────────────────────────────────────────────────────────────┐
│                     FRONTEND LAYER (Port 8501)                  │
│                                                                 │
│    🎨 Streamlit UI                                             │
│    ├─ 💬 Chat Interface                                        │
│    ├─ 📤 Document Upload                                       │
│    ├─ 📚 Document Management                                   │
│    └─ ⚙️ Settings & Config                                     │
└────────────────────────┬────────────────────────────────────────┘
                         │ HTTP/REST
┌────────────────────────▼────────────────────────────────────────┐
│                    API LAYER (Port 8000)                       │
│                                                                 │
│    🔌 FastAPI Application                                      │
│    ├─ ❤️ Health Checks (/api/health)                           │
│    ├─ 📄 Documents API (/api/documents/*)                      │
│    ├─ 💬 Chat API (/api/chat)                                  │
│    └─ 🗂️ Conversations API (/api/conversations/*)              │
└────────────────────────┬────────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────┐
         │               │               │
┌────────▼────────┐  ┌───▼───────────────┴──────────┬──────────────┐
│ BUSINESS LOGIC  │  │    DATA STORAGE LAYER         │  LLM LAYER   │
│                 │  │                               │              │
│ 🧠 RAG Service  │  │ 🗄️ PostgreSQL (Port 5432)    │ 🤖 OpenAI    │
├─ Orchestration  │  │   ├─ Users metadata          │ GPT-4o       │
├─ Prompt eng.    │  │   ├─ Documents               │              │
└─────────────────┘  │   ├─ Conversations           │ 🦙 Ollama    │
                     │   ├─ Messages                │ Local LLM    │
│ 📑 Doc Service  │  │   └─ Sources                │              │
├─ PDF extraction │  │                               │ 🧬 Embeddings│
├─ Chunking       │  │ 🔍 ChromaDB (Port 8000)      │ text-emb-3-s │
└─────────────────┘  │   ├─ Vector embeddings      │              │
                     │   └─ Chunk metadata          │              │
│ 💾 Conversation │  │                               │              │
├─ History mgmt   │  └───────────────────────────────┴──────────────┘
└─────────────────┘
         │
┌────────▼──────────────────────────────────────────────────────────┐
│                 INFRASTRUCTURE LAYER                             │
│                                                                  │
│    🐳 Docker Compose Orchestration                              │
│    └─ 🌐 chatbot_network (Bridge Network)                       │
│       ├─ Service Discovery                                      │
│       ├─ Health Checks                                          │
│       ├─ Volume Management                                      │
│       └─ Log Aggregation                                        │
└──────────────────────────────────────────────────────────────────┘
```

## 2️⃣ Fluxo de Funcionamento Completo

### A. Upload de Documento 📤

```
1️⃣ User Upload
   └─ Seleciona PDF em drag-and-drop (Frontend)
   
2️⃣ Validação
   ├─ Verificar extensão ✅ .pdf
   ├─ Verificar tamanho ✅ < 50MB
   └─ Scanning de vírus (futuro)
   
3️⃣ Extração de Texto
   └─ PyMuPDF:
      ├─ Página por página
      ├─ Preserva metadados (título, autor)
      └─ Detecta PDFs corrompidos
   
4️⃣ Chunking de Texto
   └─ RecursiveCharacterTextSplitter:
      ├─ Tamanho: 500 tokens
      ├─ Overlap: 100 tokens
      └─ Preserva números de página
   
5️⃣ Geração de Embeddings
   └─ OpenAI text-embedding-3-small OU Ollama:
      ├─ Dimensionalidade: 1536
      ├─ Batch processing
      └─ Retry com exponential backoff
   
6️⃣ Armazenamento
   ├─ ChromaDB: Embeddings + metadata
   └─ PostgreSQL: Document metadata
   
7️⃣ Indexação Completa
   └─ Status: "indexed" ✅
```

### B. Chat com RAG 💬

```
1️⃣ User Question
   └─ "Quais são os sintomas de COVID-19?"
   
2️⃣ Conversation Management
   ├─ Se nova: Cria conversation_id único
   └─ Se existente: Recupera histórico
   
3️⃣ Query Embedding
   └─ Gera embedding da pergunta:
      ├─ Mesmo modelo de embeddings
      ├─ Mesma dimensionalidade (1536)
      └─ Tempo: ~200ms
   
4️⃣ Semantic Search em ChromaDB
   ├─ Cosine similarity search
   ├─ Top-K = 5 resultados
   ├─ Min score = 0.5
   └─ Tempo: ~200ms
   
5️⃣ Context Retrieval
   ├─ Texto do chunk
   ├─ Documento origem
   ├─ Página exata
   └─ Score de relevância
   
6️⃣ Prompt Formatting
   └─ System + Context + Question Pattern:
      
      SYSTEM:
      "Você é um assistente inteligente de vigilância em saúde.
       Responda APENAS baseado no contexto fornecido.
       Se não tiver informação, diga 'Não encontrei info sobre isso'."
      
      CONTEXT:
      [5 chunks mais relevantes com separadores]
      
      QUESTION:
      [pergunta do usuário]
   
7️⃣ LLM Call
   └─ OpenAI GPT-4o OU Ollama (conforme config):
      ├─ Temperatura: 0 (determinístico)
      ├─ Max tokens: 2000
      ├─ Timeout: 30s
      └─ Tempo: ~5000ms
   
8️⃣ Source Extraction
   ├─ Identifica chunks citados
   ├─ Extrai documento + página
   ├─ Calcula confidence score
   └─ Armazena em message_sources
   
9️⃣ Response Storage
   └─ PostgreSQL:
      ├─ conversation_id
      ├─ user message
      ├─ assistant response
      ├─ sources list
      └─ processing_time_ms
   
🔟 Frontend Display
   └─ Exibe resposta com:
      ├─ Mensagem formatada
      ├─ Expandable sources section
      ├─ Confidence score
      └─ Processing time
```

### C. Fluxo de Conversação 🗂️

```
Message 1: "O que é vigilância epidemiológica?"
└─ Response baseado em chunks específicos
   └─ Source: Manual de Epidemiologia, pg 45

Message 2: "Quais são as principais doenças?"
└─ Novo RAG search, mas conversation histórico acessível
   └─ Pode refazer busca com contexto anterior

Message 3: "Como fazer notificação?"
└─ Reutiliza conversation_id
   └─ Histórico completo disponível

└─ Usuário pode revisar conversação inteira com sources
```

## 3️⃣ Fluxos de Dados Detalhados

### Upload Pipeline
```
PDF File (50MB max)
  │
  ├─→ [Validation] ─── Size/Ext Check ───→ ✅ Pass / ❌ Reject
  │
  ├─→ [Extraction] ─── PyMuPDF ───→ Raw Text (preserve pages)
  │
  ├─→ [Chunking] ─── RecursiveCharSplitter ───→ List[str]
  │                  (500 tokens, 100 overlap)
  │
  ├─→ [Embedding] ─── OpenAI/Ollama ───→ List[Vector[1536]]
  │
  ├─→ [Storage] ───┬─→ ChromaDB (vectors)
  │                └─→ PostgreSQL (metadata)
  │
  └─→ [Indexing Complete] ✅
```

### Chat Pipeline
```
Question: "Quais sintomas?"
  │
  ├─→ [Embedding] ─── Query ───→ Vector[1536]
  │
  ├─→ [Search] ─── ChromaDB ───→ Top 5 Chunks
  │                             + Similarity Scores
  │
  ├─→ [Formatting] ─── RAG Prompt ───→ Well-structured Prompt
  │
  ├─→ [LLM Call] ─── OpenAI/Ollama ───→ Response Text
  │                  (temp=0, max=2000)
  │
  ├─→ [Processing] ─── Extract Sources ───→ Chunks Cited
  │
  ├─→ [Storage] ─── PostgreSQL ───→ Conversation Record
  │
  └─→ [Response] ───→ {response, sources, confidence, time}
```

## 4️⃣ Garantias de Qualidade

| Requisito | Implementação | Validação |
|-----------|---|---|
| **RNF01** < 10s | Async processing, caching | Latency monitoring |
| **RNF05** Anti-hallucination | Context-only generation, fallback msgs | Source verification |
| **RNF06** Criptografia | pgcrypto, TLS ready | Security audit |
| **RNF12** Observabilidade | Logs estruturados, health checks | Dashboard setup |

## 5️⃣ Exemplo de Requisição/Resposta

### POST /api/chat

**Request:**
```json
{
  "message": "Quais são os sintomas de COVID-19?",
  "conversation_id": "conv-abc123",
  "use_ollama": false
}
```

**Response:**
```json
{
  "conversation_id": "conv-abc123",
  "message": "Quais são os sintomas de COVID-19?",
  "response": "De acordo com os documentos de vigilância sanitária, os sintomas comuns incluem febre, tosse seca, cansaço, perda de olfato e paladar...",
  "sources": [
    {
      "document_name": "protocolo-covid-19.pdf",
      "page": 12,
      "text_snippet": "Febre alta acima de 37.8°C é um sintoma comum...",
      "similarity_score": 0.94
    },
    {
      "document_name": "guia-epidemiologia.pdf",
      "page": 45,
      "text_snippet": "Tosse seca sem expectoração é frequente...",
      "similarity_score": 0.89
    }
  ],
  "confidence": 0.91,
  "processing_time_ms": 3245
}
```

---

**Criado em**: 18 de Abril de 2026  
**Versão**: 0.1.0

