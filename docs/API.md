# API Specification - Chatbot RAG

## Base URL
```
http://localhost:8000/api
```

---

## Health Check

### GET /health
Health status of application and dependencies.

**Response:**
```json
{
  "status": "healthy",
  "database": "connected",
  "vectordb": "connected",
  "llm": "available",
  "timestamp": "2026-04-18T10:30:00Z"
}
```

**Status Codes:**
- `200`: All systems operational
- `503`: Service unavailable

---

## Documents

### POST /documents/upload
Upload a PDF for indexing.

**Request:**
```bash
curl -X POST "http://localhost:8000/api/documents/upload" \
  -H "Authorization: Bearer {token}" \
  -F "file=@document.pdf" \
  -F "description=Protocol for COVID-19"
```

**Parameters:**
- `file` (form-data, required): PDF file
- `description` (query, optional): Document description

**Response:**
```json
{
  "id": "doc-123",
  "filename": "document.pdf",
  "status": "processing",
  "message": "Document uploaded successfully"
}
```

**Status Codes:**
- `200`: Successful upload
- `400`: Invalid file format or size > 50MB
- `401`: Unauthorized
- `413`: Payload too large

---

### GET /documents
List all documents for authenticated user.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/documents?skip=0&limit=10" \
  -H "Authorization: Bearer {token}"
```

**Query Parameters:**
- `skip` (int, default=0): Pagination offset
- `limit` (int, default=10): Items per page

**Response:**
```json
[
  {
    "id": "doc-123",
    "filename": "protocol.pdf",
    "description": "COVID-19 guidelines",
    "file_size": 2048000,
    "pages": 45,
    "created_at": "2026-04-18T10:00:00Z",
    "updated_at": "2026-04-18T10:00:00Z"
  }
]
```

**Status Codes:**
- `200`: Success
- `401`: Unauthorized

---

### GET /documents/{document_id}
Get details of a specific document.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/documents/doc-123" \
  -H "Authorization: Bearer {token}"
```

**Response:**
```json
{
  "id": "doc-123",
  "filename": "protocol.pdf",
  "description": "COVID-19 guidelines",
  "file_size": 2048000,
  "pages": 45,
  "is_indexed": true,
  "created_at": "2026-04-18T10:00:00Z",
  "updated_at": "2026-04-18T10:00:00Z"
}
```

**Status Codes:**
- `200`: Success
- `404`: Document not found
- `401`: Unauthorized

---

### DELETE /documents/{document_id}
Delete a document and remove from vector DB.

**Request:**
```bash
curl -X DELETE "http://localhost:8000/api/documents/doc-123" \
  -H "Authorization: Bearer {token}"
```

**Response:**
```json
{
  "status": "deleted",
  "message": "Document and embeddings removed"
}
```

**Status Codes:**
- `200`: Success
- `404`: Document not found
- `401`: Unauthorized

---

## Chat

### POST /chat
Send a message and receive RAG-based response.

**Request:**
```bash
curl -X POST "http://localhost:8000/api/chat" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Quais são os sintomas de COVID-19?",
    "conversation_id": "conv-123",
    "use_ollama": false
  }'
```

**Body Parameters:**
- `message` (string, required): User question (max 5000 chars)
- `conversation_id` (string, optional): Existing conversation ID
- `use_ollama` (boolean, optional, default=false): Use local Ollama instead of OpenAI

**Response:**
```json
{
  "conversation_id": "conv-123",
  "message": "Quais são os sintomas de COVID-19?",
  "response": "De acordo com os documentos de vigilância sanitária...",
  "sources": [
    {
      "document_name": "protocol.pdf",
      "page": 12,
      "text_snippet": "Os sintomas comuns incluem...",
      "similarity_score": 0.92
    }
  ],
  "confidence": 0.89,
  "processing_time_ms": 3240
}
```

**Response Fields:**
- `confidence`: Overall confidence score (0.0-1.0)
- `sources`: Array of referenced document chunks
- `processing_time_ms`: Time to generate response

**Status Codes:**
- `200`: Success
- `400`: Invalid message format
- `401`: Unauthorized
- `503`: LLM service unavailable

---

### GET /conversations
List all conversations for authenticated user.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/conversations?skip=0&limit=10" \
  -H "Authorization: Bearer {token}"
```

**Query Parameters:**
- `skip` (int, default=0): Pagination offset
- `limit` (int, default=10): Items per page

**Response:**
```json
[
  {
    "id": "conv-123",
    "title": "COVID-19 Symptoms",
    "messages_count": 5,
    "created_at": "2026-04-18T09:00:00Z",
    "updated_at": "2026-04-18T10:30:00Z"
  }
]
```

**Status Codes:**
- `200`: Success
- `401`: Unauthorized

---

### GET /conversations/{conversation_id}
Get full conversation history with all messages and sources.

**Request:**
```bash
curl -X GET "http://localhost:8000/api/conversations/conv-123" \
  -H "Authorization: Bearer {token}"
```

**Response:**
```json
{
  "id": "conv-123",
  "title": "COVID-19 Discussion",
  "created_at": "2026-04-18T09:00:00Z",
  "messages": [
    {
      "role": "user",
      "content": "Quais são os sintomas?",
      "created_at": "2026-04-18T09:00:00Z"
    },
    {
      "role": "assistant",
      "content": "De acordo com os documentos...",
      "sources": [
        {
          "document_name": "protocol.pdf",
          "page": 12,
          "text_snippet": "...",
          "similarity_score": 0.92
        }
      ],
      "created_at": "2026-04-18T09:00:05Z"
    }
  ]
}
```

**Status Codes:**
- `200`: Success
- `404`: Conversation not found
- `401`: Unauthorized

---

### DELETE /conversations/{conversation_id}
Delete a conversation and all its messages.

**Request:**
```bash
curl -X DELETE "http://localhost:8000/api/conversations/conv-123" \
  -H "Authorization: Bearer {token}"
```

**Response:**
```json
{
  "status": "deleted",
  "message": "Conversation and all messages removed"
}
```

**Status Codes:**
- `200`: Success
- `404`: Conversation not found
- `401`: Unauthorized

---

## Error Response Format

All error responses follow this format:

```json
{
  "detail": "Error message describing what went wrong",
  "error_code": "INVALID_REQUEST",
  "timestamp": "2026-04-18T10:30:00Z"
}
```

**Common Error Codes:**
- `INVALID_REQUEST`: Malformed request
- `UNAUTHORIZED`: Missing or invalid auth token
- `NOT_FOUND`: Resource not found
- `FILE_TOO_LARGE`: Uploaded file exceeds 50MB
- `INVALID_FILE_TYPE`: File is not PDF
- `VECTOR_DB_ERROR`: ChromaDB connection issue
- `LLM_ERROR`: OpenAI/Ollama API error
- `RATE_LIMIT_EXCEEDED`: Too many requests

---

## Authentication (TODO)

Currently endpoints are open. Future implementation:

```bash
# Get access token
curl -X POST "http://localhost:8000/api/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=user@example.com&password=password"

# Use token in subsequent requests
curl -X GET "http://localhost:8000/api/documents" \
  -H "Authorization: Bearer {access_token}"
```

---

## Rate Limiting (TODO)

Recommended limits:
- Document uploads: 10 per hour per user
- Chat messages: 100 per hour per user
- API calls: 1000 per hour per user

Header response:
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1713447000
```

