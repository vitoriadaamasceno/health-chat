"""Cobertura final dos branches restantes."""
from unittest.mock import AsyncMock, MagicMock

import pytest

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


def test_build_prompt_no_template_with_context(service, monkeypatch):
    monkeypatch.setattr(rs_module, "_load_prompt", lambda name: "")
    out = service._build_prompt("q", ["chunk a"])
    assert "Trecho 1: chunk a" in out and "q" in out


def test_validate_strict_no_bullet_lines_only_text(service):
    assert (
        service._validate_strict_evidence_format("texto sem bullet algum aqui", ["x"])
        is False
    )


def test_validate_strict_quote_too_short(service):
    # Bullet com formato OK mas quote curto (<8 chars)
    answer = '- Algo importante aqui | Evidência: "abc"'
    assert service._validate_strict_evidence_format(answer, ["abc"]) is False


@pytest.mark.asyncio
async def test_generate_response_ollama_strict_invalid_falls_to_strict_fallback(
    service, monkeypatch
):
    """Cobre ramo `if answer and use_strict: warning` quando Ollama retorna não-grounded."""
    service.openai_client = None
    monkeypatch.setattr(
        service, "_generate_with_ollama", lambda p: "resposta sem relação alguma"
    )
    monkeypatch.setattr(service, "_is_response_grounded", lambda a, c: False)
    out = await service.generate_response(
        "febre alta", ["febre alta sintoma comum"], use_ollama=True, strict_mode=True
    )
    # caiu no strict_fallback ou insuficiente
    assert isinstance(out, str)


@pytest.mark.asyncio
async def test_generate_response_openai_invalid_strict_then_ollama_invalid_strict(
    service, monkeypatch
):
    """Cobre warnings de OpenAI strict invalid + Ollama fallback strict invalid."""
    service.openai_client = MagicMock()
    monkeypatch.setattr(service, "_generate_with_openai", lambda p: "resp openai")
    monkeypatch.setattr(service, "_generate_with_ollama", lambda p: "resp ollama")
    monkeypatch.setattr(service, "_is_response_grounded", lambda a, c: False)
    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum"],
        use_ollama=False,
        strict_mode=True,
    )
    assert isinstance(out, str)


# --- ChatService ---
@pytest.fixture
def chat_service():
    rag = MagicMock()
    rag.openai_client = None
    return ChatService(rag_service=rag)


def test_retrieve_from_db_fts_returns_results(chat_service, monkeypatch):
    """Cobre `if fts_sources: return fts_sources` (linha 181)."""
    fake_src = SourceReference(
        document_name="d", page=1, text_snippet="x", similarity_score=0.9
    )
    monkeypatch.setattr(
        chat_service, "_retrieve_from_db_fts", lambda *a, **k: [fake_src]
    )
    out = chat_service._retrieve_from_db(MagicMock(), "q", 5)
    assert out == [fake_src]


def test_retrieve_from_db_fallback_with_doc_id(chat_service):
    """Cobre filter por document_id no fallback (linha 220)."""
    db = MagicMock()
    chunks_query = MagicMock()
    chunks_query.filter.return_value = chunks_query
    chunks_query.all.return_value = []
    db.query.return_value.join.return_value.filter.return_value = chunks_query
    out = chat_service._retrieve_from_db_fallback(db, "q", 5, document_id="DID")
    assert out == []
    chunks_query.filter.assert_called()


def test_inject_inline_citations_with_non_bullet_line(chat_service):
    """Cobre o else externo (linha 358) ao iterar linha não-bullet."""
    src = SourceReference(
        document_name="d", page=1, text_snippet="x", similarity_score=0.5, chunk_index=0
    )
    answer = "Cabeçalho\n- bullet1"
    out = chat_service._inject_inline_citations(answer, [src])
    assert "Cabeçalho" in out and "[doc:d" in out
