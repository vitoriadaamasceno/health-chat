# Diagramas - Chatbot RAG

## 1. Arquitetura em alto nível

```text
┌────────────────────────────────────────────────────────────┐
│ Frontend Streamlit                                         │
│ app.py | features/chat.py | features/documents.py          │
└───────────────────────────────┬────────────────────────────┘
                                │ HTTP / SSE
┌───────────────────────────────▼────────────────────────────┐
│ FastAPI                                                    │
│ /api/chat | /api/chat/stream | /api/documents | /health    │
└───────────────┬───────────────────────┬────────────────────┘
                │                       │
                │                       │
┌───────────────▼──────────────┐  ┌────▼─────────────────────┐
│ ChatService                  │  │ Document ingestion       │
│ - guardrails                 │  │ - PyMuPDF                │
│ - rewrite_query              │  │ - OCR fallback           │
│ - hybrid retrieval           │  │ - chunking com overlap   │
│ - RRF merge                  │  │ - persistência SQL       │
└───────────────┬──────────────┘  └────┬─────────────────────┘
                │                       │
      ┌─────────▼─────────┐   ┌────────▼────────┐
      │ RAGService        │   │ PostgreSQL      │
      │ - embeddings      │   │ documents       │
      │ - prompts         │   │ document_chunks │
      │ - Chroma query    │   │ conversations   │
      │ - LLM generation  │   │ messages        │
      └─────────┬─────────┘   └────────┬────────┘
                │                      │
         ┌──────▼──────┐      ┌────────▼────────┐
         │ ChromaDB    │      │ OpenAI/Ollama   │
         │ vetores     │      │ geração/embeds  │
         └─────────────┘      └─────────────────┘
```

## 2. Fluxo de upload e indexação

```text
Usuário envia PDF
  -> valida extensão e tamanho
  -> extrai texto com PyMuPDF
  -> se página vier vazia, tenta OCR com Tesseract
  -> divide por chunks com overlap
  -> salva documento e chunks no PostgreSQL
  -> gera embeddings por provider configurado
  -> salva vetores no ChromaDB com metadata
     {document_id, chunk_index, page, document_name, embedding_version, embedding_provider, user_id}
  -> retorna etapas do pipeline para o frontend
```

## 3. Fluxo de chat síncrono

```text
Pergunta do usuário
  -> ChatService aplica guardrails
  -> carrega histórico recente da conversa
  -> RAGService.rewrite_query gera pergunta auto-contida
  -> busca vetorial no ChromaDB
  -> busca lexical no PostgreSQL via plainto_tsquery/to_tsvector
  -> fusiona resultados com Reciprocal Rank Fusion
  -> filtra, deduplica e calcula score final
  -> monta prompt versionado
  -> OpenAI ou Ollama gera resposta
  -> resposta recebe citações inline [doc:... p.... chunk:...]
  -> persiste mensagens e fontes
  -> devolve response + sources + confidence + processing_time_ms
```

## 4. Fluxo de chat com SSE

```text
Frontend -> POST /api/chat/stream
  -> backend executa o mesmo pipeline de chat
  -> StreamingResponse emite eventos token a token
  -> frontend usa st.write_stream para renderização incremental
  -> evento final envia metadados consolidados
  -> frontend mostra tempo, confiança e painel de fontes
```

## 5. Isolamento por usuário

```text
JWT opcional
  -> dependencies.py resolve current_user
  -> upload salva Document.user_id
  -> indexação no Chroma grava metadata.user_id
  -> retrieval vetorial aplica filtro por user_id quando autenticado
  -> conversas e mensagens também ficam vinculadas ao usuário
```

## 6. Fluxo opcional de LangGraph

```text
START
  -> rewrite_query
  -> retrieve_hybrid
  -> generate
  -> validate_grounding
  -> END

Obs.: no estado atual o projeto mantém scaffold e fallback sequencial.
```