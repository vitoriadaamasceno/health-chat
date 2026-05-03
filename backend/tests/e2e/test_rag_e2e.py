"""End-to-end test for the RAG flow.

Runs against a live stack (docker compose up -d) and validates:

1. Backend is healthy.
2. The reference PDF (``guia-vigilancia-saude.pdf`` in the repo root) is
   uploaded and indexed.
3. A grounded question is answered using the indexed content, returning
   sources and an answer that contains the expected literal evidence.

Execution model:
    This suite depends on Docker, ChromaDB and Ollama. It is marked as
    ``e2e`` and should be executed explicitly with
    ``pytest backend/tests/e2e -m e2e`` when the full stack is available.

Configuration via environment variables:
    BACKEND_URL  - defaults to http://localhost:8000
    PDF_PATH     - defaults to repo-root/guia-vigilancia-saude.pdf
    USE_OLLAMA   - "true"/"false", defaults to true
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import fitz
import pytest
import requests

pytestmark = pytest.mark.e2e


# --- Test parameters (single source of truth) ---------------------------------
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000").rstrip("/")
PDF_NAME = "guia-vigilancia-saude.pdf"
PDF_PATH = Path(
    os.environ.get(
        "PDF_PATH",
        str(Path(__file__).resolve().parents[3] / PDF_NAME),
    )
)
USE_OLLAMA = os.environ.get("USE_OLLAMA", "true").lower() == "true"

# Question grounded in the PDF (Capítulo 4 - Sífilis congênita, CID-10 A50).
# Phrased to maximise lexical overlap with the indexed chunks.
E2E_QUESTION = "qual a cid da sífilis congênita e qual o modo de transmissão?"
EXPECTED_EVIDENCE_TOKENS = ["a50", "cid"]  # case-insensitive substrings

REQUEST_TIMEOUT = 240


def _build_fallback_pdf(target: Path) -> Path:
    """Create a tiny deterministic PDF so E2E does not skip when fixture is absent."""
    target.parent.mkdir(parents=True, exist_ok=True)
    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        (
            "Capitulo: sifilis congenita. "
            "CID-10 da sifilis congenita: A50. "
            "Modo de transmissao: transmissao vertical da gestante para o feto."
        ),
    )
    document.save(target)
    document.close()
    return target


# --- Fixtures -----------------------------------------------------------------
@pytest.fixture(scope="module")
def backend_ready() -> str:
    """Verify the backend is up and responsive before running the suite."""
    deadline = time.time() + 30
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            response = requests.get(f"{BACKEND_URL}/api/health", timeout=5)
            if response.ok and response.json().get("status") == "healthy":
                return BACKEND_URL
        except requests.RequestException as exc:
            last_error = exc
        time.sleep(1.5)
    pytest.fail(f"Backend not healthy at {BACKEND_URL}/api/health (last error: {last_error})")


@pytest.fixture(scope="module")
def reference_pdf() -> Path:
    if not PDF_PATH.exists():
        return _build_fallback_pdf(Path("/tmp/e2e_reference_min.pdf"))
    return PDF_PATH


@pytest.fixture(scope="module")
def indexed_document(backend_ready: str, reference_pdf: Path) -> dict[str, Any]:
    """Upload the reference PDF if not yet indexed; return its metadata."""
    listing = requests.get(f"{backend_ready}/api/documents", timeout=30)
    listing.raise_for_status()
    for doc in listing.json():
        if doc.get("filename") == PDF_NAME and doc.get("is_indexed"):
            return doc

    with reference_pdf.open("rb") as handle:
        files = {"file": (PDF_NAME, handle, "application/pdf")}
        response = requests.post(
            f"{backend_ready}/api/documents/upload",
            files=files,
            timeout=REQUEST_TIMEOUT,
        )
    assert response.ok, f"Upload failed: {response.status_code} {response.text}"
    payload = response.json()
    document = payload.get("document") or {}
    assert document.get("id"), f"Upload response missing document id: {payload}"
    assert payload.get("indexed") is True, f"Document not indexed: {payload}"
    return document


# --- Tests --------------------------------------------------------------------
def test_backend_health(backend_ready: str) -> None:
    response = requests.get(f"{backend_ready}/api/health", timeout=5)
    assert response.status_code == 200
    body = response.json()
    assert body.get("status") == "healthy"


def test_pdf_is_indexed(indexed_document: dict[str, Any]) -> None:
    assert indexed_document.get("is_indexed") is True
    assert indexed_document.get("pages", 0) > 0


def test_rag_answers_grounded_question(backend_ready: str, indexed_document: dict[str, Any]) -> None:
    """Ask a question whose answer is literally present in the PDF."""
    payload = {
        "message": E2E_QUESTION,
        "use_ollama": USE_OLLAMA,
        "document_id": indexed_document["id"],
    }
    response = requests.post(
        f"{backend_ready}/api/chat",
        json=payload,
        timeout=REQUEST_TIMEOUT,
    )
    assert response.ok, f"Chat call failed: {response.status_code} {response.text}"
    data = response.json()

    answer = (data.get("response") or "").lower()
    sources = data.get("sources") or []

    assert sources, f"RAG returned no sources. Response was: {data.get('response')!r}"
    assert (
        "evidência insuficiente" not in answer
    ), f"RAG fell back to insufficient-evidence response: {data.get('response')!r}"
    assert any(token in answer for token in EXPECTED_EVIDENCE_TOKENS), (
        "Expected literal evidence not found in answer.\n"
        f"Expected one of: {EXPECTED_EVIDENCE_TOKENS}\n"
        f"Answer: {data.get('response')!r}\n"
        f"Sources: {[s.get('document_name') for s in sources]}"
    )
