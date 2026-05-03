"""Cobertura dos stubs DocumentService e ConversationService."""
import pytest

from app.services.rag.rag_service import ConversationService, DocumentService


@pytest.mark.asyncio
async def test_document_service_stubs():
    s = DocumentService()
    assert await s.process_pdf("x") is None
    assert await s.validate_file("a.pdf", 100) is None


@pytest.mark.asyncio
async def test_conversation_service_stubs():
    s = ConversationService()
    assert await s.create_conversation() is None
    assert await s.create_conversation(title="t") is None
    assert await s.add_message("c", "user", "hi") is None
    assert await s.get_conversation_history("c") is None
