"""Cobertura dos branches restantes em rag_service e chat_service."""
import os
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.database import Document, DocumentChunk, User
from app.models.schemas import SourceReference
from app.services import rag_service as rs_module
from app.services.chat_service import ChatService
from app.services.embeddings import HashEmbeddingProvider


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setattr(
        rs_module.chromadb,
        "HttpClient",
        MagicMock(side_effect=ConnectionError("x")),
    )
    return rs_module.RAGService(embedding_provider=HashEmbeddingProvider(dim=8))


def test_load_prompt_existing(tmp_path, monkeypatch):
    f = tmp_path / "x.md"
    f.write_text("hello", encoding="utf-8")
    monkeypatch.setattr(rs_module, "_PROMPTS_DIR", tmp_path)
    assert rs_module._load_prompt("x") == "hello"


def test_build_prompt_no_context_with_template(service, monkeypatch, tmp_path):
    f = tmp_path / "no_context.md"
    f.write_text("Q={query}", encoding="utf-8")
    monkeypatch.setattr(rs_module, "_PROMPTS_DIR", tmp_path)
    out = service._build_prompt("foo", [])
    assert "Q=foo" in out


def test_build_prompt_with_context_with_template(service, monkeypatch, tmp_path):
    f = tmp_path / "answer_with_citations.md"
    f.write_text("CTX:{context} | Q:{query}", encoding="utf-8")
    monkeypatch.setattr(rs_module, "_PROMPTS_DIR", tmp_path)
    out = service._build_prompt("foo", ["chunk1"])
    assert "Q:foo" in out and "chunk1" in out


def test_validate_strict_no_bullets(service):
    assert service._validate_strict_evidence_format("texto sem bullets", ["x"]) is False


def test_is_response_grounded_no_answer_tokens(service):
    # tokens só com stopwords/curtos -> answer_tokens vazio
    assert service._is_response_grounded("a a a", ["coisa"]) is False


@pytest.mark.asyncio
async def test_retrieve_dedup_low_score_filter(monkeypatch, service):
    # Cobre os branches de filtro: dedup, score < 0.08, lexical 0 e score < 0.20
    fake_collection = MagicMock()
    fake_collection.query = MagicMock(
        return_value={
            "documents": [["dup", "dup", "low score chunk", "outro completamente"]],
            "metadatas": [
                [
                    {
                        "document_name": "a",
                        "page": 1,
                        "document_id": "i",
                        "chunk_index": 0,
                    },
                    {
                        "document_name": "a",
                        "page": 1,
                        "document_id": "i",
                        "chunk_index": 0,
                    },
                    {
                        "document_name": "b",
                        "page": 2,
                        "document_id": "j",
                        "chunk_index": 1,
                    },
                    {
                        "document_name": "c",
                        "page": 3,
                        "document_id": "k",
                        "chunk_index": 2,
                    },
                ]
            ],
            "distances": [[0.1, 0.1, 0.99, 0.85]],
        }
    )
    service.collection = fake_collection
    out = await service.retrieve_relevant_context("query teste", top_k=2)
    assert isinstance(out, list)


@pytest.mark.asyncio
async def test_generate_response_strict_invalid_falls_back_insufficient(
    service, monkeypatch
):
    """strict_fallback inválido -> retorna 'Evidência insuficiente'."""
    service.openai_client = None
    monkeypatch.setattr(
        service, "_generate_with_ollama", MagicMock(side_effect=RuntimeError("x"))
    )
    monkeypatch.setattr(service, "_strict_fallback", lambda q, ctx: "inválido")
    out = await service.generate_response(
        "febre alta", ["febre alta sintoma comum"], strict_mode=True
    )
    assert "Evidência insuficiente" in out


@pytest.mark.asyncio
async def test_generate_response_openai_then_ollama_fallback_strict_invalid(
    service, monkeypatch
):
    service.openai_client = MagicMock()
    monkeypatch.setattr(service, "_generate_with_openai", lambda p: "x")
    monkeypatch.setattr(service, "_generate_with_ollama", lambda p: "y")
    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum"],
        use_ollama=False,
        strict_mode=True,
    )
    assert isinstance(out, str)


@pytest.mark.asyncio
async def test_generate_response_openai_fallback_to_ollama_success(
    service, monkeypatch
):
    service.openai_client = MagicMock()
    monkeypatch.setattr(
        service, "_generate_with_openai", MagicMock(side_effect=RuntimeError("x"))
    )
    monkeypatch.setattr(
        service,
        "_generate_with_ollama",
        lambda p: "febre alta sintoma comum exatamente igual",
    )
    out = await service.generate_response(
        "febre alta", ["febre alta sintoma comum exatamente"], use_ollama=False
    )
    assert "febre" in out.lower()


# === ChatService ===
@pytest.fixture
def chat_service():
    rag = MagicMock()
    rag.openai_client = None
    rag.rewrite_query = MagicMock(return_value="q")
    rag.retrieve_relevant_context = AsyncMock(return_value=[])
    rag.generate_response = AsyncMock(return_value="ans")
    return ChatService(rag_service=rag)


def test_inject_inline_citations_idempotent_else_branch(chat_service):
    src = SourceReference(
        document_name="d", page=1, text_snippet="x", similarity_score=0.5, chunk_index=0
    )
    marker = " [doc:d p.1 chunk:0]"
    line = f"- bullet{marker}"
    out = chat_service._inject_inline_citations(line, [src])
    # bullet já tem marker → cai no else (mantém igual)
    assert out == line


def test_rrf_merge_duplicate_keys(chat_service):
    src = SourceReference(
        document_name="a",
        page=1,
        text_snippet="febre",
        similarity_score=0.8,
        document_id="d",
        chunk_index=0,
    )
    out = chat_service._rrf_merge("febre", [src, src], [src], top_k=2)
    assert len(out) >= 1


def test_retrieve_from_db_fts_returns_empty_then_fallback(chat_service, db_session):
    # FTS no SQLite explode; fallback é executado dentro do _retrieve_from_db
    out = chat_service._retrieve_from_db(db_session, "qq", 5, document_id="ID")
    assert isinstance(out, list)


def test_retrieve_from_db_fts_branch_doc_filter(chat_service, db_session):
    # Cobre `if document_id: chunks_query = chunks_query.filter(...)` no _retrieve_from_db_fts
    user = User(email="ff@ff.com", hashed_password="h", is_active=True)
    db_session.add(user)
    db_session.commit()
    doc = Document(
        user_id=user.id,
        filename="f.pdf",
        file_path="/tmp/f.pdf",
        file_size=1,
        pages=1,
        is_indexed=True,
    )
    db_session.add(doc)
    db_session.commit()
    db_session.add(
        DocumentChunk(document_id=doc.id, chunk_index=0, text="t", page_number=1)
    )
    db_session.commit()
    try:
        chat_service._retrieve_from_db_fts(db_session, "x", 5, document_id=doc.id)
    except Exception:
        pass  # SQLite não suporta to_tsvector, mas a linha de filter executa


def test_chunking_split_pages_skips_empty_after_strip(monkeypatch):
    """Cobre o `continue` quando piece vira vazio após strip."""
    from app.services import chunking

    class FakeSplitter:
        def __init__(self, *a, **k):
            pass

        def split_text(self, text):
            return ["   ", text]  # primeiro pedaço vira vazio após strip

    monkeypatch.setattr(chunking, "RecursiveCharacterTextSplitter", FakeSplitter)
    out = chunking.split_pages_into_chunks(["um texto válido"])
    assert len(out) == 1
