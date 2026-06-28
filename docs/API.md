# API Specification - Chatbot RAG

## Base URL

```text
http://localhost:8000/api
```

## Convenções

- Autenticação JWT Bearer é suportada e opcional em parte dos fluxos. Quando presente, o backend isola documentos, conversas e recuperação vetorial por `user_id`.
- Rate limiting é aplicado em `POST /chat`, `POST /chat/stream` e `POST /documents/upload` via `slowapi`.
- O fluxo de chat usa retrieval híbrido: busca vetorial no ChromaDB + busca lexical com Postgres full-text search, mescladas por Reciprocal Rank Fusion.
- Geração de resposta usa OpenAI como padrão. Se OpenAI falhar ou não estiver configurado, o backend faz fallback automático para Ollama e sinaliza isso nos campos `llm_provider` e `llm_fallback_reason`.
- Embeddings podem usar OpenAI, Ollama ou hash embedding para fallback local.

## Health

### GET /health

Verifica saúde da aplicação e conectividade com dependências.

Resposta exemplo:

```json
{
  "status": "healthy",
  "database": "connected",
  "chromadb": "connected",
  "llm": "connected",
  "timestamp": "2026-04-25T15:30:00Z"
}
```

Status codes:

- `200`: aplicação pronta
- `503`: alguma dependência crítica indisponível

## Documents

### POST /documents/upload

Faz upload de um PDF, extrai texto com PyMuPDF, aplica OCR fallback quando necessário, gera chunks com overlap, persiste os chunks no Postgres e indexa no ChromaDB.

Request:

```bash
curl -X POST "http://localhost:8000/api/documents/upload?description=Fluxo%20de%20notificacao" \
  -H "Authorization: Bearer {token}" \
  -F "file=@documento.pdf"
```

Parâmetros:

- `file` (multipart/form-data, obrigatório): arquivo PDF
- `description` (query string, opcional): descrição do documento

Resposta exemplo:

```json
{
  "document": {
    "id": "doc-123",
    "filename": "documento.pdf",
    "description": "Fluxo de notificacao",
    "file_size": 2048000,
    "pages": 18,
    "is_indexed": true,
    "created_at": "2026-04-25T15:30:00Z",
    "updated_at": "2026-04-25T15:30:02Z"
  },
  "stages": [
    {"step": "received", "status": "success", "message": "Arquivo recebido pelo backend"},
    {"step": "saved_file", "status": "success", "message": "Arquivo salvo no disco com sucesso"},
    {"step": "saved_db", "status": "success", "message": "Documento e chunks salvos no banco com sucesso"},
    {"step": "indexed", "status": "success", "message": "Documento indexado no banco e no ChromaDB com 42 chunks"}
  ]
}
```

Status codes:

- `200`: upload concluído
- `400`: PDF inválido ou erro de processamento
- `401`: token inválido quando auth estiver exigida
- `413`: arquivo excede o limite configurado
- `429`: rate limit excedido

### GET /documents

Lista os documentos persistidos no banco.

```bash
curl -X GET "http://localhost:8000/api/documents?skip=0&limit=10"
```

Parâmetros de query:

- `skip` (int, padrão `0`)
- `limit` (int, padrão `10`)

Resposta exemplo:

```json
[
  {
    "id": "doc-123",
    "filename": "protocolo.pdf",
    "description": "COVID-19 guidelines",
    "file_size": 2048000,
    "pages": 45,
    "is_indexed": true,
    "created_at": "2026-04-25T10:00:00Z",
    "updated_at": "2026-04-25T10:00:02Z"
  }
]
```

### GET /documents/{document_id}

Retorna os metadados de um documento específico.

### DELETE /documents/{document_id}

Remove documento do Postgres e seus chunks do ChromaDB.

Resposta exemplo:

```json
{
  "status": "deleted",
  "message": "Document and embeddings removed"
}
```

## Chat

### POST /chat

Executa o fluxo completo de chat síncrono.

Body:

```json
{
  "message": "Quais sao os sinais de alerta?",
  "conversation_id": "conv-123",
  "document_id": "doc-123",
  "strict_mode": true,
  "stream": false
}
```

Campos do body:

- `message` (string, obrigatório): pergunta do usuário
- `conversation_id` (string, opcional): continua uma conversa existente
- `document_id` (string, opcional): restringe retrieval a um documento
- `use_ollama` (boolean, opcional, legado): campo mantido apenas por compatibilidade; atualmente é ignorado pelo backend
- `strict_mode` (boolean, opcional): força resposta no formato estrito validado por evidência
- `stream` (boolean, opcional): compatibilidade de payload; o stream efetivo é feito pelo endpoint SSE

Comportamento do provider:

- OpenAI é tentado primeiro quando configurado.
- Se OpenAI falhar em tempo de execução, o backend refaz a geração com Ollama automaticamente.
- Se OpenAI não estiver configurado, Ollama é usado diretamente.

Resposta exemplo:

```json
{
  "conversation_id": "conv-123",
  "message": "Quais sao os sinais de alerta?",
  "response": "- Saturacao baixa exige atencao imediata | Evidência: \"saturacao de oxigenio abaixo de 95%\" [doc:protocolo.pdf p.12 chunk:4]",
  "sources": [
    {
      "document_name": "protocolo.pdf",
      "page": 12,
      "text_snippet": "saturacao de oxigenio abaixo de 95%...",
      "similarity_score": 0.83,
      "document_id": "doc-123",
      "chunk_index": 4
    }
  ],
  "confidence": 0.81,
  "processing_time_ms": 1840,
  "llm_provider": "ollama",
  "llm_fallback_reason": "OpenAI indisponivel/com erro; resposta gerada via Ollama"
}
```

Campos adicionais da resposta:

- `llm_provider` (string, opcional): provider que gerou a resposta final (`openai` ou `ollama`)
- `llm_fallback_reason` (string, opcional): motivo textual do fallback quando a resposta nao foi gerada pelo provider primario

### POST /chat/stream

Mesmo contrato de entrada do `/chat`, mas responde como `text/event-stream`.

Eventos emitidos:

- `data: {"token": "texto"}`: token incremental
- `data: {"done": true, "conversation_id": "...", "confidence": 0.8, "processing_time_ms": 1200, "sources": [...], "llm_provider": "openai", "llm_fallback_reason": null}`: metadados finais

Exemplo:

```bash
curl -N -X POST "http://localhost:8000/api/chat/stream" \
  -H "Content-Type: application/json" \
  -d '{"message":"Quais sao os sintomas?"}'
```

### GET /conversations

Lista conversas do usuário autenticado. Sem usuário autenticado, retorna lista vazia.

### GET /conversations/{conversation_id}

Retorna histórico completo da conversa, incluindo mensagens e fontes persistidas.

### DELETE /conversations/{conversation_id}

Remove a conversa e todas as mensagens associadas.

## Modelo de resposta de fontes

```json
{
  "document_name": "protocolo.pdf",
  "page": 12,
  "text_snippet": "trecho utilizado na resposta",
  "similarity_score": 0.83,
  "document_id": "doc-123",
  "chunk_index": 4
}
```

## Erros

Formato base:

```json
{
  "detail": "Mensagem de erro"
}
```

Erros comuns:

- `400`: entrada inválida ou falha de processamento do documento
- `401`: token inválido ou ausente em fluxo protegido
- `404`: documento ou conversa inexistente
- `429`: limite de taxa excedido
- `503`: indisponibilidade do modelo de linguagem ou da camada vetorial