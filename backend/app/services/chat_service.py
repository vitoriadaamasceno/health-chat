"""Application service responsible for chat orchestration."""
from __future__ import annotations

import logging
import math
import time
from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.models.database import Conversation, Document, DocumentChunk, Message, MessageSource
from app.models.schemas import ChatRequest, ChatResponse, SourceReference
from app.services.rag.rag_service import RAGService
from app.services.services_of_chat.guardrails import Guardrails
from app.services.services_of_chat.langgraph_flow import LangGraphFlow
from app.services.services_of_chat.observability import trace_step
from app.services.services_of_chat.reranker import build_reranker
from app.services.services_of_chat.source_filter import SourceFilter

logger = logging.getLogger(__name__)


class ChatService:
    """Coordinate retrieval, ranking and answer generation for chat requests."""

    def __init__(
        self,
        rag_service: RAGService | None = None,
        guardrails: Guardrails | None = None,
        source_filter: SourceFilter | None = None,
    ):
        self.rag_service = rag_service or RAGService()
        self._reranker = build_reranker()
        self._guardrails = guardrails or Guardrails()
        self._source_filter = source_filter or SourceFilter()

    async def handle_chat(
        self,
        request: ChatRequest,
        db: Session,
        user_id: str | None = None,
    ) -> ChatResponse:
        start_time = time.time()
        conversation = self._ensure_conversation(db, request.conversation_id, user_id=user_id)
        conversation_id = conversation.id if conversation else (request.conversation_id or str(uuid4()))

        query = self._apply_guardrails(request.message)
        history = self._history_as_turns(db, conversation_id) if conversation else []

        llm_fallback_reason: str | None = None
        llm_provider = "openai"

        # Captura das fontes retornadas pelo retrieve_fn para uso pós-grafo
        # (citações inline, confidence, persistência).
        _sources_ref: list[SourceReference] = []

        async def _retrieve_fn(q: str) -> list[str]:
            srcs = await self._retrieve_sources(db, q, request.document_id, user_id=user_id)
            _sources_ref.clear()
            _sources_ref.extend(srcs)
            return [s.text_snippet for s in srcs]

        async def _generate_fn(q: str, ctx: list[str]) -> str:
            nonlocal llm_provider, llm_fallback_reason

            try:
                answer = await self.rag_service.generate_response(
                    query=q,
                    context=ctx,
                    use_ollama=False,
                    strict_mode=request.strict_mode,
                    raise_on_openai_error=True,
                )
            except Exception as exc:  # noqa: BLE001 - fallback deliberado para LLM local
                logger.warning("OpenAI failed, falling back to Ollama: %s", exc)
                llm_provider = "ollama"
                llm_fallback_reason = "OpenAI indisponivel/com erro; resposta gerada via Ollama"
                return await self.rag_service.generate_response(
                    query=q,
                    context=ctx,
                    use_ollama=True,
                    strict_mode=request.strict_mode,
                )

            if self.rag_service.openai_client is None:
                llm_provider = "ollama"
                llm_fallback_reason = "OpenAI nao configurado; resposta gerada via Ollama"
            else:
                llm_provider = "openai"
                llm_fallback_reason = None
            return answer

        flow = LangGraphFlow(
            rewrite_fn=lambda q, h: self.rag_service.rewrite_query(q, history=h),
            retrieve_fn=_retrieve_fn,
            generate_fn=_generate_fn,
        )

        with trace_step(
            "langgraph_pipeline",
            query=query,
            history_size=len(history),
            provider=llm_provider,
        ) as span:
            result = await flow.run_async(query, history)
            standalone_query = result["query"]
            sources = list(_sources_ref)
            answer = result["answer"]
            span.set_output(
                standalone_query=standalone_query,
                sources_found=len(sources),
                answer_length=len(answer or ""),
            )
        answer = self._inject_inline_citations(answer, sources)

        if self._is_insufficient_evidence(answer):
            sources = []

        confidence = self._calculate_confidence(sources)
        processing_time = (time.time() - start_time) * 1000

        if conversation:
            self._persist_messages(
                db=db,
                conversation=conversation,
                user_message=query,
                assistant_message=answer,
                processing_time_ms=processing_time,
                sources=sources,
            )

        return ChatResponse(
            conversation_id=conversation_id,
            message=query,
            response=answer,
            sources=sources,
            confidence=confidence,
            processing_time_ms=processing_time,
            llm_provider=llm_provider,
            llm_fallback_reason=llm_fallback_reason,
        )

    async def _retrieve_sources(
        self,
        db: Session,
        query: str,
        document_id: str | None = None,
        user_id: str | None = None,
    ) -> list[SourceReference]:
        vector_sources: list[SourceReference] = []
        try:
            vector_sources = await self.rag_service.retrieve_relevant_context(
                query=query,
                top_k=settings.retrieval_top_k,
                document_id=document_id,
                user_id=user_id,
            )
        except Exception as exc:
            logger.warning("Failed to retrieve context from ChromaDB: %s", exc)
            vector_sources = []

        lexical_sources = self._retrieve_from_db(
            db,
            query,
            settings.retrieval_top_k * 2,
            document_id=document_id,
        )

        merged = self._rrf_merge(
            query=query,
            vector_sources=vector_sources,
            lexical_sources=lexical_sources,
            top_k=settings.retrieval_top_k,
        )
        if getattr(self._reranker, "available", False):
            with trace_step("rerank", reranker=self._reranker.name, candidates=len(merged)) as span:
                merged = self._reranker.rerank(query, merged)
                span.set_output(reranked=len(merged))
        return self._filter_sources_for_query(query, merged, settings.retrieval_top_k)

    def _retrieve_from_db(
        self,
        db: Session,
        query: str,
        top_k: int,
        document_id: str | None = None,
    ) -> list[SourceReference]:
        """Full-text lexical search using Postgres tsvector/tsquery."""
        try:
            fts_sources = self._retrieve_from_db_fts(db, query, top_k, document_id)
            if fts_sources:
                return fts_sources
            # FTS can be too restrictive for long natural-language prompts.
            return self._retrieve_from_db_fallback(db, query, top_k, document_id)
        except Exception as exc:
            logger.warning("Postgres FTS failed, falling back to keyword overlap: %s", exc)
            return self._retrieve_from_db_fallback(db, query, top_k, document_id)

    def _retrieve_from_db_fts(
        self,
        db: Session,
        query: str,
        top_k: int,
        document_id: str | None = None,
    ) -> list[SourceReference]:
        """Postgres plainto_tsquery full-text search with ts_rank scoring."""
        lang = "portuguese"
        ts_rank = func.ts_rank(
            func.to_tsvector(lang, DocumentChunk.text),
            func.plainto_tsquery(lang, query),
        )
        chunks_query = (
            db.query(DocumentChunk, Document, ts_rank.label("rank"))
            .join(Document, Document.id == DocumentChunk.document_id)
            .filter(Document.is_indexed.is_(True))
            .filter(func.to_tsvector(lang, DocumentChunk.text).op("@@")(func.plainto_tsquery(lang, query)))
            .order_by(ts_rank.desc())
        )
        if document_id:
            chunks_query = chunks_query.filter(Document.id == document_id)

        results = chunks_query.limit(top_k).all()
        sources = []
        for chunk, document, rank in results:
            sources.append(
                SourceReference(
                    document_name=document.filename,
                    page=chunk.page_number,
                    text_snippet=chunk.text[:500],
                    similarity_score=float(rank),
                    document_id=document.id,
                    chunk_index=chunk.chunk_index,
                )
            )
        return sources

    def _retrieve_from_db_fallback(
        self,
        db: Session,
        query: str,
        top_k: int,
        document_id: str | None = None,
    ) -> list[SourceReference]:
        """Python keyword-overlap fallback when tsvector is unavailable."""
        chunks_query = (
            db.query(DocumentChunk, Document)
            .join(Document, Document.id == DocumentChunk.document_id)
            .filter(Document.is_indexed.is_(True))
        )
        if document_id:
            chunks_query = chunks_query.filter(Document.id == document_id)
        chunks = chunks_query.all()

        ranked = []
        for chunk, document in chunks:
            score = self._keyword_overlap_score(query, chunk.text)
            if score > 0:
                ranked.append((score, chunk, document))

        ranked.sort(key=lambda item: item[0], reverse=True)
        sources = []
        for score, chunk, document in ranked[:top_k]:
            sources.append(
                SourceReference(
                    document_name=document.filename,
                    page=chunk.page_number,
                    text_snippet=chunk.text[:500],
                    similarity_score=score,
                    document_id=document.id,
                    chunk_index=chunk.chunk_index,
                )
            )
        return sources

    def _rrf_merge(
        self,
        query: str,
        vector_sources: list[SourceReference],
        lexical_sources: list[SourceReference],
        top_k: int,
    ) -> list[SourceReference]:
        """Merge retrieval lists using Reciprocal Rank Fusion (RRF)."""
        k = 60.0
        merged: dict[str, tuple[float, SourceReference]] = {}

        def source_key(source: SourceReference) -> str:
            return "|".join(
                [
                    source.document_id or "",
                    str(source.chunk_index) if source.chunk_index is not None else "",
                    source.document_name,
                    str(source.page),
                    self._normalize_snippet(source.text_snippet),
                ]
            )

        for rank, source in enumerate(vector_sources, start=1):
            key = source_key(source)
            score = 1.0 / (k + rank)
            if key in merged:
                merged[key] = (merged[key][0] + score, merged[key][1])
            else:
                merged[key] = (score, source)

        for rank, source in enumerate(lexical_sources, start=1):
            key = source_key(source)
            score = 1.0 / (k + rank)
            if key in merged:
                merged[key] = (merged[key][0] + score, merged[key][1])
            else:
                merged[key] = (score, source)

        ranked = sorted(merged.values(), key=lambda item: item[0], reverse=True)
        enriched: list[SourceReference] = []
        for fused_score, source in ranked[: max(top_k * 2, top_k)]:
            lexical = self._keyword_overlap_score(query, source.text_snippet)
            source.similarity_score = (settings.hybrid_alpha * fused_score) + ((1 - settings.hybrid_alpha) * lexical)
            enriched.append(source)
        return enriched

    def _filter_sources_for_query(
        self,
        query: str,
        sources: list[SourceReference],
        top_k: int,
    ) -> list[SourceReference]:
        return self._source_filter.filter(query, sources, top_k)

    def _keyword_overlap_score(self, query: str, text: str) -> float:
        return self._source_filter.keyword_overlap_score(query, text)

    def _normalize_snippet(self, text: str) -> str:
        return self._source_filter.normalize_snippet(text)

    def _apply_guardrails(self, message: str) -> str:
        return self._guardrails.sanitize_user_message(message)

    def _inject_inline_citations(self, answer: str, sources: list[SourceReference]) -> str:
        if not answer or not sources:
            return answer
        lines = answer.splitlines()
        bullet_idx = 0
        updated: list[str] = []
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("- "):
                source = sources[min(bullet_idx, len(sources) - 1)]
                marker = f" [doc:{source.document_name} p.{source.page}" + (
                    f" chunk:{source.chunk_index}]" if source.chunk_index is not None else "]"
                )
                if marker not in line:
                    updated.append(line + marker)
                else:
                    updated.append(line)
                bullet_idx += 1
            else:
                updated.append(line)
        return "\n".join(updated)

    def _ensure_conversation(
        self, db: Session, conversation_id: str | None, user_id: str | None
    ) -> Conversation | None:
        # Sem autenticação ativa, mantém comportamento compatível sem persistir conversa.
        if not user_id:
            return None

        if conversation_id:
            existing = (
                db.query(Conversation)
                .filter(Conversation.id == conversation_id, Conversation.user_id == user_id)
                .first()
            )
            if existing:
                return existing

        conversation = Conversation(id=conversation_id or str(uuid4()), user_id=user_id)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation

    def _history_as_turns(self, db: Session, conversation_id: str) -> list[str]:
        messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .limit(12)
            .all()
        )
        turns: list[str] = []
        for msg in messages:
            role = "Usuário" if msg.role == "user" else "Assistente"
            turns.append(f"{role}: {msg.content}")
        return turns

    def _persist_messages(
        self,
        db: Session,
        conversation: Conversation,
        user_message: str,
        assistant_message: str,
        processing_time_ms: float,
        sources: list[SourceReference],
    ) -> None:
        user_msg = Message(conversation_id=conversation.id, role="user", content=user_message)
        assistant_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=assistant_message,
            processing_time_ms=processing_time_ms,
        )
        db.add(user_msg)
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)

        for source in sources:
            db.add(
                MessageSource(
                    message_id=assistant_msg.id,
                    document_name=source.document_name,
                    page_number=source.page,
                    text_snippet=source.text_snippet,
                    similarity_score=source.similarity_score,
                )
            )
        conversation.updated_at = assistant_msg.created_at
        db.add(conversation)
        db.commit()

    def _is_insufficient_evidence(self, answer: str) -> bool:
        return self._guardrails.is_insufficient_evidence(answer)

    def _calculate_confidence(self, sources: list[SourceReference]) -> float:
        if not sources:
            return 0.0
        avg = sum(source.similarity_score for source in sources) / len(sources)
        # Simple calibration: sigmoid that also rewards multiple corroborating sources.
        calibrated = 1.0 / (1.0 + math.exp(-6.0 * (avg - 0.35)))
        corroboration = min(0.15, 0.03 * len(sources))
        return max(0.0, min(1.0, calibrated + corroboration))
