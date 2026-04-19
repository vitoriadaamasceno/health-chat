"""
Chat endpoints
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import Optional, List
import logging
import time
import re
from uuid import uuid4
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import get_db
from app.models.database import Document, DocumentChunk
from app.models.schemas import ChatRequest, ChatResponse
from app.services.rag_service import RAGService

logger = logging.getLogger(__name__)
router = APIRouter()


def _keyword_overlap_score(query: str, text: str) -> float:
    query_terms = {term for term in re.findall(r"[a-zA-Z0-9áéíóúãõâêôç]+", query.lower()) if len(term) > 2}
    if not query_terms:
        return 0.0
    text_terms = set(re.findall(r"[a-zA-Z0-9áéíóúãõâêôç]+", text.lower()))
    overlap = len(query_terms.intersection(text_terms))
    return overlap / max(1, len(query_terms))


def _filter_sources_for_query(query: str, sources: List, top_k: int) -> List:
    ranked = []
    for source in sources:
        lexical = _keyword_overlap_score(query, source.text_snippet)
        blended = (0.6 * float(source.similarity_score)) + (0.4 * lexical)
        if blended <= 0:
            continue
        source.similarity_score = blended
        ranked.append((blended, source))

    ranked.sort(key=lambda item: item[0], reverse=True)

    filtered = []
    seen = set()
    for score, source in ranked:
        normalized = re.sub(r"\s+", " ", source.text_snippet.strip().lower())
        if normalized in seen:
            continue
        if score < 0.10:
            continue
        seen.add(normalized)
        filtered.append(source)
        if len(filtered) >= top_k:
            break
    return filtered


def _retrieve_from_db(db: Session, query: str, top_k: int) -> List:
    chunks = (
        db.query(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(Document.is_indexed.is_(True))
        .all()
    )

    ranked = []
    for chunk, document in chunks:
        score = _keyword_overlap_score(query, chunk.text)
        if score > 0:
            ranked.append((score, chunk, document))

    ranked.sort(key=lambda item: item[0], reverse=True)
    sources = []
    for score, chunk, document in ranked[:top_k]:
        from app.models.schemas import SourceReference

        sources.append(
            SourceReference(
                document_name=document.filename,
                page=chunk.page_number,
                text_snippet=chunk.text[:500],
                similarity_score=score,
            )
        )
    return sources


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: Session = Depends(get_db)):
    """
    Send a message and get a RAG-based response.
    
    Process:
    1. Receive user message
    2. Generate embedding for the message
    3. Search in ChromaDB for relevant chunks (top_k=5)
    4. Format prompt with retrieved context
    5. Call OpenAI/Ollama LLM
    6. Extract sources and format response
    
    Returns: Response with sources, confidence score, and processing time
    """
    start_time = time.time()
    conversation_id = request.conversation_id or str(uuid4())
    rag_service = RAGService()

    try:
        sources = await rag_service.retrieve_relevant_context(
            query=request.message,
            top_k=settings.retrieval_top_k,
        )
    except Exception as exc:
        logger.warning("Failed to retrieve context from ChromaDB: %s", exc)
        sources = []

    if not sources:
        sources = _retrieve_from_db(db, request.message, settings.retrieval_top_k)

    sources = _filter_sources_for_query(request.message, sources, settings.retrieval_top_k)

    context: List[str] = [source.text_snippet for source in sources]
    answer = await rag_service.generate_response(
        query=request.message,
        context=context,
        use_ollama=bool(request.use_ollama),
    )

    normalized_answer = (answer or "").lower()
    if "evidência insuficiente" in normalized_answer or "não encontrei evidência suficiente" in normalized_answer:
        sources = []

    confidence = 0.0
    if sources:
        confidence = sum(source.similarity_score for source in sources) / len(sources)

    processing_time = (time.time() - start_time) * 1000

    return ChatResponse(
        conversation_id=conversation_id,
        message=request.message,
        response=answer,
        sources=sources,
        confidence=confidence,
        processing_time_ms=processing_time
    )


@router.get("/conversations")
async def list_conversations(skip: int = 0, limit: int = 10):
    """List all conversations for current user."""
    # TODO: Implement conversation listing
    
    return []


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str):
    """Get conversation history with all messages and sources."""
    # TODO: Implement conversation retrieval
    
    raise HTTPException(status_code=404, detail="Conversation not found")


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str):
    """Delete a conversation and all its messages."""
    # TODO: Implement conversation deletion
    
    return {"status": "deleted"}
