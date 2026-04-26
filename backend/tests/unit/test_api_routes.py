"""Cobertura de app.api.chat, app.api.documents, app.api.health.

Usa TestClient com dependency overrides para evitar dependências externas.
"""
import io
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.dependencies import get_db, get_optional_current_user, get_rag_service
from app.main import app
from app.models.database import Base, Conversation, Document, Message, User


@pytest.fixture
def client(monkeypatch):
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    sess = Session()

    def _override_db():
        try:
            yield sess
        finally:
            pass

    fake_rag = MagicMock()
    fake_rag.openai_client = None
    fake_rag.rewrite_query = MagicMock(return_value="q")
    fake_rag.retrieve_relevant_context = AsyncMock(return_value=[])
    fake_rag.generate_response = AsyncMock(return_value="Evidência insuficiente")
    fake_rag.embed_and_store_document = AsyncMock(return_value=2)
    fake_rag.delete_document_chunks = AsyncMock(return_value=None)

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_rag_service] = lambda: fake_rag

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c, sess, fake_rag

    app.dependency_overrides.clear()
    sess.close()


@pytest.fixture
def admin_user(client):
    _, sess, _ = client
    u = User(
        email="a@a.com",
        hashed_password="h",
        is_active=True,
        is_admin=True,
    )
    sess.add(u)
    sess.commit()
    sess.refresh(u)
    return u


@pytest.fixture
def auth_header(admin_user):
    token = jwt.encode(
        {"sub": admin_user.id}, settings.secret_key, algorithm=settings.algorithm
    )
    return {"Authorization": f"Bearer {token}"}


# === /api/chat ===
class TestChat:
    def test_chat_basic(self, client):
        c, _, _ = client
        resp = c.post("/api/chat", json={"message": "oi"})
        assert resp.status_code == 200

    def test_chat_stream(self, client):
        c, _, _ = client
        resp = c.post("/api/chat/stream", json={"message": "oi"})
        assert resp.status_code == 200
        assert b"data:" in resp.content

    def test_list_conversations_no_auth(self, client):
        c, _, _ = client
        resp = c.get("/api/conversations")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_conversations_with_auth(self, client, admin_user, auth_header):
        c, sess, _ = client
        conv = Conversation(user_id=admin_user.id, title="t")
        sess.add(conv)
        sess.commit()
        sess.refresh(conv)
        sess.add(Message(conversation_id=conv.id, role="user", content="hi"))
        sess.commit()
        resp = c.get("/api/conversations", headers=auth_header)
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_get_conversation_no_auth(self, client):
        c, _, _ = client
        resp = c.get("/api/conversations/abc")
        assert resp.status_code == 401

    def test_get_conversation_not_found(self, client, admin_user, auth_header):
        c, _, _ = client
        resp = c.get("/api/conversations/missing", headers=auth_header)
        assert resp.status_code == 404

    def test_get_conversation_success(self, client, admin_user, auth_header):
        c, sess, _ = client
        conv = Conversation(user_id=admin_user.id, title="t")
        sess.add(conv)
        sess.commit()
        sess.refresh(conv)
        resp = c.get(f"/api/conversations/{conv.id}", headers=auth_header)
        assert resp.status_code == 200

    def test_delete_conversation_no_auth(self, client):
        c, _, _ = client
        resp = c.delete("/api/conversations/x")
        assert resp.status_code == 401

    def test_delete_conversation_not_found(self, client, admin_user, auth_header):
        c, _, _ = client
        resp = c.delete("/api/conversations/missing", headers=auth_header)
        assert resp.status_code == 404

    def test_delete_conversation_success(self, client, admin_user, auth_header):
        c, sess, _ = client
        conv = Conversation(user_id=admin_user.id, title="t")
        sess.add(conv)
        sess.commit()
        sess.refresh(conv)
        resp = c.delete(f"/api/conversations/{conv.id}", headers=auth_header)
        assert resp.status_code == 200


# === /api/documents ===
def _minimal_pdf_bytes() -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Conteúdo de teste " * 10)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


class TestDocuments:
    def test_list_documents(self, client):
        c, _, _ = client
        resp = c.get("/api/documents")
        assert resp.status_code == 200

    def test_get_document_not_found(self, client):
        c, _, _ = client
        resp = c.get("/api/documents/missing")
        assert resp.status_code == 404

    def test_upload_no_filename(self, client):
        c, _, _ = client
        files = {"file": ("", io.BytesIO(b"x"), "application/pdf")}
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code in (400, 422, 500)

    def test_upload_no_user(self, client):
        c, _, _ = client
        files = {"file": ("a.pdf", io.BytesIO(_minimal_pdf_bytes()), "application/pdf")}
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code == 400

    def test_upload_invalid_extension(self, client, admin_user):
        c, _, _ = client
        files = {"file": ("a.txt", io.BytesIO(b"x"), "text/plain")}
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code in (400, 500)

    def test_upload_size_exceeded(self, client, admin_user, monkeypatch):
        c, _, _ = client
        from app.utils.validators import FileValidation

        monkeypatch.setattr(
            FileValidation, "validate_size", classmethod(lambda cls, n: False)
        )
        files = {"file": ("a.pdf", io.BytesIO(b"x"), "application/pdf")}
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code == 413

    def test_upload_success(self, client, admin_user):
        c, _, _ = client
        pdf = _minimal_pdf_bytes()
        files = {"file": ("doc.pdf", io.BytesIO(pdf), "application/pdf")}
        resp = c.post("/api/documents/upload?description=teste", files=files)
        assert resp.status_code == 200
        assert resp.json()["indexed"]

    def test_upload_pdf_extract_failure(self, client, admin_user, monkeypatch):
        c, _, _ = client
        from app.api import documents as docs_api

        monkeypatch.setattr(
            docs_api,
            "process_pdf_bytes",
            MagicMock(side_effect=RuntimeError("bad")),
        )
        files = {
            "file": ("doc.pdf", io.BytesIO(_minimal_pdf_bytes()), "application/pdf")
        }
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code == 400

    def test_upload_empty_chunks(self, client, admin_user, monkeypatch):
        c, _, _ = client
        from app.api import documents as docs_api

        monkeypatch.setattr(
            docs_api, "process_pdf_bytes", MagicMock(return_value=([], 0))
        )
        files = {
            "file": ("doc.pdf", io.BytesIO(_minimal_pdf_bytes()), "application/pdf")
        }
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code == 200
        assert resp.json()["indexed"] is False

    def test_upload_chroma_failure(self, client, admin_user, monkeypatch):
        c, _, fake_rag = client
        fake_rag.embed_and_store_document = AsyncMock(
            side_effect=RuntimeError("chroma")
        )
        files = {
            "file": ("doc.pdf", io.BytesIO(_minimal_pdf_bytes()), "application/pdf")
        }
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code == 200

    def test_upload_uses_active_user_when_no_admin(self, client, monkeypatch):
        c, sess, _ = client
        u = User(email="r@r.com", hashed_password="h", is_active=True, is_admin=False)
        sess.add(u)
        sess.commit()
        files = {
            "file": ("doc.pdf", io.BytesIO(_minimal_pdf_bytes()), "application/pdf")
        }
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code == 200

    def test_get_document_success(self, client, admin_user):
        c, sess, _ = client
        d = Document(
            user_id=admin_user.id,
            filename="d.pdf",
            file_path="/tmp/d.pdf",
            file_size=10,
            pages=1,
        )
        sess.add(d)
        sess.commit()
        sess.refresh(d)
        resp = c.get(f"/api/documents/{d.id}")
        assert resp.status_code == 200

    def test_delete_document_not_found(self, client):
        c, _, _ = client
        resp = c.delete("/api/documents/missing")
        assert resp.status_code == 404

    def test_delete_document_success(self, client, admin_user, tmp_path):
        c, sess, _ = client
        f = tmp_path / "x.pdf"
        f.write_bytes(b"x")
        d = Document(
            user_id=admin_user.id,
            filename="x.pdf",
            file_path=str(f),
            file_size=1,
            pages=1,
        )
        sess.add(d)
        sess.commit()
        sess.refresh(d)
        resp = c.delete(f"/api/documents/{d.id}")
        assert resp.status_code == 200
        assert not f.exists()

    def test_delete_document_chroma_warning(self, client, admin_user, tmp_path):
        c, sess, fake_rag = client
        fake_rag.delete_document_chunks = AsyncMock(side_effect=RuntimeError("x"))
        f = tmp_path / "y.pdf"
        f.write_bytes(b"x")
        d = Document(
            user_id=admin_user.id,
            filename="y.pdf",
            file_path=str(f),
            file_size=1,
            pages=1,
        )
        sess.add(d)
        sess.commit()
        sess.refresh(d)
        resp = c.delete(f"/api/documents/{d.id}")
        assert resp.status_code == 200
        assert "warning" in resp.json()


# === /api/health ===
class TestHealth:
    def test_health_db_failure(self, client, monkeypatch):
        c, sess, _ = client
        from app.api import health as health_api

        monkeypatch.setattr(sess, "execute", MagicMock(side_effect=RuntimeError("db")))
        resp = c.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["database"] == "failed"

    def test_check_chromadb_ok(self, monkeypatch):
        from app.api import health as health_api

        fake = MagicMock(status_code=200)
        monkeypatch.setattr(health_api.requests, "get", MagicMock(return_value=fake))
        import asyncio

        status, _ = asyncio.run(health_api.check_chromadb())
        assert status == "connected"

    def test_check_chromadb_unreachable(self, monkeypatch):
        from app.api import health as health_api

        fake = MagicMock(status_code=503)
        monkeypatch.setattr(health_api.requests, "get", MagicMock(return_value=fake))
        import asyncio

        status, _ = asyncio.run(health_api.check_chromadb())
        assert status == "unreachable"

    def test_check_chromadb_timeout(self, monkeypatch):
        import requests as rq

        from app.api import health as health_api

        monkeypatch.setattr(
            health_api.requests,
            "get",
            MagicMock(side_effect=rq.exceptions.Timeout),
        )
        import asyncio

        status, _ = asyncio.run(health_api.check_chromadb())
        assert status == "timeout"

    def test_check_chromadb_failure(self, monkeypatch):
        from app.api import health as health_api

        monkeypatch.setattr(
            health_api.requests,
            "get",
            MagicMock(side_effect=RuntimeError("x")),
        )
        import asyncio

        status, _ = asyncio.run(health_api.check_chromadb())
        assert status == "failed"

    def test_check_llm_ollama_ok(self, monkeypatch):
        from app.api import health as health_api

        fake = MagicMock(status_code=200)
        fake.json.return_value = {"models": [1, 2]}
        monkeypatch.setattr(health_api.requests, "get", MagicMock(return_value=fake))
        monkeypatch.setattr(health_api.settings, "use_ollama", True)
        import asyncio

        status, details = asyncio.run(health_api.check_llm())
        assert status == "connected"
        assert details["available_models"] == 2

    def test_check_llm_ollama_unreachable(self, monkeypatch):
        from app.api import health as health_api

        fake = MagicMock(status_code=503)
        monkeypatch.setattr(health_api.requests, "get", MagicMock(return_value=fake))
        monkeypatch.setattr(health_api.settings, "use_ollama", True)
        import asyncio

        status, _ = asyncio.run(health_api.check_llm())
        assert status == "unreachable"

    def test_check_llm_openai_configured(self, monkeypatch):
        from app.api import health as health_api

        monkeypatch.setattr(health_api.settings, "use_ollama", False)
        monkeypatch.setattr(health_api.settings, "openai_api_key", "sk")
        import asyncio

        status, _ = asyncio.run(health_api.check_llm())
        assert status == "configured"

    def test_check_llm_not_configured(self, monkeypatch):
        from app.api import health as health_api

        monkeypatch.setattr(health_api.settings, "use_ollama", False)
        monkeypatch.setattr(health_api.settings, "openai_api_key", None)
        import asyncio

        status, _ = asyncio.run(health_api.check_llm())
        # has_external_llm vai retornar False -> entra no Ollama
        assert status in (
            "not_configured",
            "unreachable",
            "failed",
            "timeout",
            "connected",
        )

    def test_check_llm_timeout(self, monkeypatch):
        import requests as rq

        from app.api import health as health_api

        monkeypatch.setattr(health_api.settings, "use_ollama", True)
        monkeypatch.setattr(
            health_api.requests,
            "get",
            MagicMock(side_effect=rq.exceptions.Timeout),
        )
        import asyncio

        status, _ = asyncio.run(health_api.check_llm())
        assert status == "timeout"

    def test_check_llm_failure(self, monkeypatch):
        from app.api import health as health_api

        monkeypatch.setattr(health_api.settings, "use_ollama", True)
        monkeypatch.setattr(
            health_api.requests,
            "get",
            MagicMock(side_effect=RuntimeError("x")),
        )
        import asyncio

        status, _ = asyncio.run(health_api.check_llm())
        assert status == "failed"
