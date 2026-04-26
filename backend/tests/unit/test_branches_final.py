"""Cobertura de branches específicos de api.documents (chamadas diretas ao endpoint)."""
import io
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.datastructures import Headers, UploadFile

from app.api import documents as docs_api
from app.utils.exceptions import DocumentProcessingError, InvalidFileTypeError


def _make_upload(filename, data=b"x"):
    file = io.BytesIO(data)
    upload = UploadFile(
        file=file,
        filename=filename,
        headers=Headers({"content-type": "application/pdf"}),
    )
    return upload


@pytest.mark.asyncio
async def test_upload_no_filename_direct():
    """Cobre linha 65: raise InvalidFileTypeError quando filename é vazio."""
    upload = _make_upload(filename=None)
    request = MagicMock()
    request.app.state.limiter = MagicMock()
    db = MagicMock()
    rag = MagicMock()
    with pytest.raises(InvalidFileTypeError):
        # chama a função wrapped sem rate-limit
        await docs_api.upload_document.__wrapped__(
            request=request, file=upload, description=None, db=db, rag_service=rag
        )


@pytest.mark.asyncio
async def test_upload_unlink_oserror_in_except(monkeypatch, tmp_path):
    """Cobre linhas 225-226: try/except OSError no cleanup do upload."""
    # PDF mínimo válido
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "ola mundo " * 20)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    pdf_bytes = buf.getvalue()

    upload = _make_upload(filename="teste.pdf", data=pdf_bytes)
    request = MagicMock()
    request.app.state.limiter = MagicMock()

    db = MagicMock()
    user = MagicMock()
    user.id = "u1"
    monkeypatch.setattr(docs_api, "_get_active_user", lambda d: user)

    # process_pdf_bytes ok, mas db.commit explode
    db.commit.side_effect = RuntimeError("boom")

    rag = MagicMock()
    rag.embed_and_store_document = AsyncMock(return_value=1)

    monkeypatch.setattr(docs_api.settings, "upload_directory", str(tmp_path))

    # força file_path.exists() True e unlink OSError
    original_unlink = Path.unlink

    def bad_unlink(self, *a, **k):
        raise OSError("perm")

    monkeypatch.setattr(Path, "unlink", bad_unlink)

    with pytest.raises(DocumentProcessingError):
        await docs_api.upload_document.__wrapped__(
            request=request, file=upload, description=None, db=db, rag_service=rag
        )


def test_health_check_llm_not_configured(monkeypatch):
    """Cobre linha 71: return 'not_configured' (use_ollama=False, has_external_llm()=True com openai_api_key vazio)."""
    import asyncio

    from app.api import health as health_api

    monkeypatch.setattr(health_api.settings, "use_ollama", False)
    # has_external_llm é método — patch via type
    monkeypatch.setattr(
        type(health_api.settings), "has_external_llm", lambda self: True
    )
    monkeypatch.setattr(health_api.settings, "openai_api_key", "")

    status, info = asyncio.run(health_api.check_llm())
    assert status == "not_configured"
    assert info["type"] == "Ollama"
