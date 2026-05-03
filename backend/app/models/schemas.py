from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


# ===== Document Models =====
class DocumentCreate(BaseModel):
    """Schema for document upload"""

    filename: str
    description: Optional[str] = None


class DocumentResponse(BaseModel):
    """Schema for document response"""

    id: str
    filename: str
    description: Optional[str] = None
    file_size: int
    pages: int
    is_indexed: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentUploadStage(BaseModel):
    """Processing stage returned during document upload."""

    step: str
    status: str
    message: str


class DocumentUploadResponse(BaseModel):
    """Detailed response from document upload endpoint."""

    status: str
    message: str
    document: DocumentResponse
    stages: List[DocumentUploadStage]
    indexed: bool = False
    chunks_created: int = 0


# ===== Chat Models =====
class ChatMessage(BaseModel):
    """Single chat message"""

    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str


class ChatRequest(BaseModel):
    """Request for chat endpoint"""

    message: str = Field(..., min_length=1, max_length=5000)
    conversation_id: Optional[str] = None
    use_ollama: Optional[bool] = Field(
        default=None,
        description="Legado: ignorado pelo backend. O provider e definido automaticamente.",
    )
    strict_mode: Optional[bool] = None
    stream: Optional[bool] = False
    document_id: Optional[str] = Field(
        default=None,
        description="If provided, restricts retrieval to chunks of this document.",
    )


class SourceReference(BaseModel):
    """Source reference for a response"""

    document_name: str
    page: int
    text_snippet: str
    similarity_score: float
    document_id: Optional[str] = None
    chunk_index: Optional[int] = None


class ChatResponse(BaseModel):
    """Response from chat endpoint"""

    conversation_id: str
    message: str
    response: str
    sources: List[SourceReference]
    confidence: float
    processing_time_ms: float
    llm_provider: Optional[str] = None
    llm_fallback_reason: Optional[str] = None


# ===== Conversation Models =====
class ConversationCreate(BaseModel):
    """Create a new conversation"""

    title: Optional[str] = None


class ConversationResponse(BaseModel):
    """Conversation response"""

    id: str
    title: Optional[str] = None
    messages_count: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ===== Health Models =====
class HealthCheck(BaseModel):
    """Health check response"""

    status: str
    database: str
    vectordb: str
    llm: str
    timestamp: datetime
