# Chatbot RAG - Arquitetura Técnica

## Visão geral

O sistema é um chatbot de vigilância em saúde orientado por evidências documentais. O backend executa um pipeline RAG híbrido, persistindo documentos, chunks, conversas e fontes. O frontend Streamlit atua como uma interface fina sobre a API FastAPI.

Objetivos centrais:

- responder apenas com base no material indexado
- manter rastreabilidade por documento, página e chunk
- suportar conversa multi-turno com histórico persistido
- oferecer operação local com Ollama e operação remota com OpenAI

## Camadas

### Frontend

O frontend foi modularizado em `frontend/frontend_app`.

- `app.py`: composition root e sidebar
- `state.py`: estado de sessão e reset de conversa
- `features/chat.py`: fluxo de chat, inclusive consumo de SSE
- `features/documents.py`: upload, listagem e exclusão de documentos
- `services/api_client.py`: cliente HTTP isolado da UI
- `ui/chat_presenters.py`: validação e renderização do formato estrito

### API FastAPI

As rotas funcionam como adaptadores finos.

- `api/chat.py`: `/chat`, `/chat/stream`, `/conversations`
- `api/documents.py`: upload, listagem, leitura e exclusão de documentos
- `api/health.py`: health check

Dependências relevantes:

- `dependencies.py`: sessão de banco, usuário atual, RAG service singleton
- `rate_limit.py`: instância compartilhada do `slowapi`
- `main.py`: bootstrap da aplicação, middleware, lifespan e handlers

### Serviços de aplicação

#### ChatService

Responsável por:

- sanitização básica contra prompt injection
- reescrita de pergunta com histórico recente
- retrieval híbrido: vetorial no Chroma + lexical via Postgres full-text search
- fusão por Reciprocal Rank Fusion
- filtragem final por relevância e deduplicação
- persistência de mensagens e fontes
- injeção de citações inline na resposta final

#### RAGService

Responsável por:

- integração com ChromaDB
- geração de embeddings por provider configurável
- carregamento de prompts versionados em `backend/app/prompts`
- geração da resposta com OpenAI ou Ollama
- armazenamento dos chunks com metadados de `document_id`, `chunk_index`, `page` e `user_id`
- recuperação vetorial com filtro por documento e por usuário

#### Chunking pipeline

Responsável por:

- extrair texto de PDFs com PyMuPDF
- aplicar OCR fallback com Tesseract quando a página não contém texto útil
- dividir texto com `RecursiveCharacterTextSplitter` usando overlap
- preservar metadados de página por chunk

#### Embedding providers

Implementados em `backend/app/services/embeddings.py`:

- OpenAI embeddings para produção
- Ollama embeddings para ambiente local
- Hash embedding determinístico para fallback de desenvolvimento/teste
- cache LRU em memória para reduzir custo e latência

## Persistência

### PostgreSQL

Armazena entidades transacionais e serve como camada lexical.

- `documents`: metadados e vínculo com usuário
- `document_chunks`: texto, página e índice de chunk
- `conversations`: contexto conversacional por usuário
- `messages` e `message_sources`: histórico e rastreabilidade de resposta

Além disso, a busca lexical usa `to_tsvector('portuguese', text)` com índice GIN funcional para melhorar o full-text search.

### ChromaDB

Armazena embeddings e metadados de retrieval. A coleção é versionada com base no provider e na versão de embedding configurada. Os metadados salvos por chunk incluem:

- `document_id`
- `document_name`
- `chunk_index`
- `page`
- `embedding_version`
- `embedding_provider`
- `user_id` quando houver autenticação

## Fluxo principal de chat

1. Frontend envia pergunta para `/chat` ou `/chat/stream`.
2. `ChatService` aplica guardrails básicos e carrega o histórico recente.
3. `RAGService.rewrite_query` transforma perguntas anafóricas em consulta auto-contida.
4. Retrieval vetorial no Chroma é executado com filtros por documento e usuário.
5. Retrieval lexical no Postgres full-text search é executado em paralelo lógico.
6. Os resultados são fundidos por RRF e refinados por score lexical.
7. `RAGService.generate_response` monta prompt versionado e chama OpenAI ou Ollama.
8. A resposta recebe citações inline e gera `sources`, `confidence` e `processing_time_ms`.
9. Quando autenticado, o histórico é persistido em `messages` e `message_sources`.
10. No endpoint SSE, os tokens são enviados incrementalmente e o evento final inclui metadados consolidados.

## Segurança e operação

- Auth JWT Bearer suportada por `dependencies.py`
- Modo opcional sem autenticação para uso local
- Rate limiting em upload e chat
- Guardrails simples para prompt injection
- Avaliação local com golden set em `backend/evaluation`
- Fluxo opcional de LangGraph mantido como scaffold com fallback sequencial devido restrição de dependências

## Decisões de projeto

- LangChain é usado de forma pontual para chunking, não para chains monolíticas.
- LangGraph não está no runtime principal por incompatibilidade de dependência com a versão atual do stack LangChain; o projeto mantém um scaffold desacoplado.
- O retrieval híbrido prioriza simplicidade operacional: ChromaDB + Postgres, sem dependência adicional de OpenSearch ou Qdrant.