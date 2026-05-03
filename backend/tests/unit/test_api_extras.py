"""Cobertura final de api.documents (error paths) e api.health (linha 71)."""
import io
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db, get_rag_service
from app.main import app
from app.models.database import Base, Document, User


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    sess = Session()

    def _override():
        try:
            yield sess
        finally:
            pass

    fake_rag = MagicMock()
    fake_rag.embed_and_store_document = AsyncMock(return_value=2)
    fake_rag.delete_document_chunks = AsyncMock(return_value=None)

    app.dependency_overrides[get_db] = _override
    app.dependency_overrides[get_rag_service] = lambda: fake_rag
    with TestClient(app) as c:
        yield c, sess, fake_rag
    app.dependency_overrides.clear()
    sess.close()


def _admin(sess):
    u = User(email="a@a.com", hashed_password="h", is_active=True, is_admin=True)
    sess.add(u)
    sess.commit()
    sess.refresh(u)
    return u


def _pdf_bytes():
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "ola mundo " * 30)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def test_upload_db_failure_rollback_and_unlink(client, monkeypatch, tmp_path):
    """Cobre o except final do upload (rollback + unlink)."""
    c, sess, _ = client
    _admin(sess)
    # Força falha após processar PDF mas no commit
    original_commit = sess.commit
    call_count = {"n": 0}

    def fail_on_second_commit():
        call_count["n"] += 1
        if call_count["n"] >= 2:
            raise RuntimeError("db boom")
        return original_commit()

    monkeypatch.setattr(sess, "commit", fail_on_second_commit)
    files = {"file": ("doc.pdf", io.BytesIO(_pdf_bytes()), "application/pdf")}
    resp = c.post("/api/documents/upload", files=files)
    assert resp.status_code in (400, 500)


def test_delete_document_db_failure(client, tmp_path):
    """Cobre exception ao deletar do DB (linhas 296-303)."""
    c, sess, fake_rag = client
    u = _admin(sess)
    f = tmp_path / "x.pdf"
    f.write_bytes(b"x")
    d = Document(
        user_id=u.id,
        filename="x.pdf",
        file_path=str(f),
        file_size=1,
        pages=1,
    )
    sess.add(d)
    sess.commit()
    sess.refresh(d)

    original_delete = sess.delete

    def boom(obj):
        raise RuntimeError("nope")

    sess.delete = boom
    try:
        resp = c.delete(f"/api/documents/{d.id}")
        assert resp.status_code == 500
    finally:
        sess.delete = original_delete


def test_delete_document_unlink_oserror(client, monkeypatch, tmp_path):
    """Cobre OSError no unlink (linhas 310-311)."""
    c, sess, _ = client
    u = _admin(sess)
    f = tmp_path / "y.pdf"
    f.write_bytes(b"x")
    d = Document(
        user_id=u.id,
        filename="y.pdf",
        file_path=str(f),
        file_size=1,
        pages=1,
    )
    sess.add(d)
    sess.commit()
    sess.refresh(d)
    from pathlib import Path

    def bad_unlink(self, *a, **k):
        raise OSError("perm")

    monkeypatch.setattr(Path, "unlink", bad_unlink)
    resp = c.delete(f"/api/documents/{d.id}")
    assert resp.status_code == 200


def test_check_llm_no_external_no_use_ollama(monkeypatch):
    """Sem OpenAI configurada, healthcheck valida o Ollama como fallback."""
    from app.api import health as health_api

    monkeypatch.setattr(health_api.settings, "openai_api_key", None)

    fake = MagicMock(status_code=200)
    fake.json.return_value = {"models": []}
    monkeypatch.setattr(health_api.requests, "get", MagicMock(return_value=fake))
    import asyncio

    status, _ = asyncio.run(health_api.check_llm())
    assert status == "connected"


def test_check_llm_openai_invalid_falls_back_to_ollama(monkeypatch):
    """Com chave inválida da OpenAI, healthcheck deve cair para Ollama."""
    from app.api import health as health_api

    monkeypatch.setattr(health_api.settings, "openai_api_key", "sk-invalid")

    openai_resp = MagicMock(status_code=401)
    ollama_resp = MagicMock(status_code=200)
    ollama_resp.json.return_value = {"models": [{"name": "llama3.2:1b"}]}

    monkeypatch.setattr(
        health_api.requests,
        "get",
        MagicMock(side_effect=[openai_resp, ollama_resp]),
    )

    import asyncio

    status, info = asyncio.run(health_api.check_llm())
    assert status == "connected"
    assert info.get("type") == "Ollama"
    assert info.get("fallback_from") == "OpenAI"


def test_upload_invalid_extension_then_validation(client):
    """Cobre branch validate_extension False após validate_pdf_filename passar (linha 77)."""
    c, sess, _ = client
    _admin(sess)
    from unittest.mock import patch

    from app.utils.validators import FileValidation

    with patch.object(FileValidation, "validate_extension", classmethod(lambda cls, n: False)):
        files = {"file": ("doc.pdf", io.BytesIO(_pdf_bytes()), "application/pdf")}
        resp = c.post("/api/documents/upload", files=files)
        assert resp.status_code == 400
