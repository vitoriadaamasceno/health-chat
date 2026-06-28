"""Chat endpoints."""
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import get_db, get_optional_current_user, get_rag_service
from app.models.database import Conversation, Message
from app.models.schemas import ChatRequest, ChatResponse
from app.rate_limit import limiter
from app.services.chat_service import ChatService
from app.services.rag.rag_service import RAGService

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(f"{settings.chat_rate_limit_per_minute}/minute")
async def chat(
    request: Request,
    chat_request: ChatRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_optional_current_user),
    rag_service: RAGService = Depends(get_rag_service),
):
    """
    Send a message and get a RAG-based response.

    Process:
    1. Receive user message
    2. Generate embedding for the message (provider-agnostic)
    3. Search in ChromaDB for relevant chunks (top_k from settings),
       optionally scoped by ``document_id``.
    4. Format prompt with retrieved context
    5. Call OpenAI/Ollama LLM
    6. Extract sources and format response

    Returns: Response with sources, confidence score, and processing time
    """
    user_id = getattr(current_user, "id", None)
    return await ChatService(rag_service=rag_service).handle_chat(chat_request, db, user_id=user_id)


@router.post("/chat/stream")
@limiter.limit(f"{settings.chat_rate_limit_per_minute}/minute")
async def chat_stream(
    request: Request,
    chat_request: ChatRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_optional_current_user),
    rag_service: RAGService = Depends(get_rag_service),
):
    """Server-sent event (SSE) response for chat completion."""
    user_id = getattr(current_user, "id", None)
    service = ChatService(rag_service=rag_service)
    result = await service.handle_chat(chat_request, db, user_id=user_id)

    async def event_stream():
        for token in result.response.split():
            yield f"data: {json.dumps({'token': token})}\n\n"
        payload = {
            "done": True,
            "conversation_id": result.conversation_id,
            "confidence": result.confidence,
            "processing_time_ms": result.processing_time_ms,
            "sources": [source.model_dump() for source in result.sources],
            "llm_provider": result.llm_provider,
            "llm_fallback_reason": result.llm_fallback_reason,
        }
        yield f"data: {json.dumps(payload)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/conversations")
async def list_conversations(
    skip: int = 0,
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user=Depends(get_optional_current_user),
):
    """List all conversations for current user."""
    user_id = getattr(current_user, "id", None)
    if not user_id:
        return []
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    response = []
    for conv in conversations:
        messages_count = db.query(Message).filter(Message.conversation_id == conv.id).count()
        response.append(
            {
                "id": conv.id,
                "title": conv.title,
                "messages_count": messages_count,
                "created_at": conv.created_at,
                "updated_at": conv.updated_at,
            }
        )
    return response


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_optional_current_user),
):
    """Get conversation history with all messages and sources."""
    user_id = getattr(current_user, "id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")

    conversation = (
        db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == user_id).first()
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = (
        db.query(Message).filter(Message.conversation_id == conversation_id).order_by(Message.created_at.asc()).all()
    )
    return {
        "id": conversation.id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": [
            {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "processing_time_ms": msg.processing_time_ms,
                "created_at": msg.created_at,
            }
            for msg in messages
        ],
    }


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_optional_current_user),
):
    """Delete a conversation and all its messages."""
    user_id = getattr(current_user, "id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")

    conversation = (
        db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == user_id).first()
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    db.delete(conversation)
    db.commit()
    return {"status": "deleted"}
