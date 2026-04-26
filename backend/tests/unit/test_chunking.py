"""Cobertura de app.services.chunking."""
import io

from app.services import chunking


def _make_pdf_bytes(text: str) -> bytes:
    """Cria PDF mínimo com PyMuPDF para testes."""
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def test_extract_pages_text_with_text():
    pdf_bytes = _make_pdf_bytes("Hello world conteúdo")
    pages, count = chunking.extract_pages_text(pdf_bytes)
    assert count == 1
    assert "Hello" in pages[0]


def test_split_pages_into_chunks_skips_empty():
    chunks = chunking.split_pages_into_chunks(["", "texto significativo " * 50])
    assert all(c["text"] for c in chunks)
    assert all(c["page_number"] == 2 for c in chunks)


def test_process_pdf_bytes_end_to_end():
    pdf_bytes = _make_pdf_bytes("conteúdo de teste " * 30)
    chunks, pages = chunking.process_pdf_bytes(pdf_bytes)
    assert pages == 1
    assert len(chunks) >= 1


def test_extract_pages_text_with_ocr_fallback(monkeypatch):
    """Página sem texto deve acionar OCR."""
    pdf_bytes = _make_pdf_bytes("")  # página em branco
    monkeypatch.setattr(chunking, "_OCR_IMPORT_OK", True)
    monkeypatch.setattr(chunking, "_ocr_page", lambda page: "texto extraído por ocr")
    pages, _ = chunking.extract_pages_text(pdf_bytes)
    assert "ocr" in pages[0]


def test_ocr_page_when_disabled(monkeypatch):
    monkeypatch.setattr(chunking, "_OCR_IMPORT_OK", False)

    class FakePage:
        number = 0

    assert chunking._ocr_page(FakePage()) == ""


def test_ocr_page_real_path(monkeypatch):
    """Cobre o try interno de _ocr_page com mock."""
    monkeypatch.setattr(chunking, "_OCR_IMPORT_OK", True)

    class FakePix:
        def tobytes(self, fmt):
            return b"fake"

    class FakePage:
        number = 1

        def get_pixmap(self, dpi):
            return FakePix()

    fake_image_module = type(
        "M", (), {"open": staticmethod(lambda buf: "fake_image")}
    )()
    monkeypatch.setattr(chunking, "Image", fake_image_module, raising=False)
    monkeypatch.setattr(
        chunking,
        "pytesseract",
        type(
            "PT",
            (),
            {"image_to_string": staticmethod(lambda img, lang=None: "ocr text")},
        )(),
        raising=False,
    )
    out = chunking._ocr_page(FakePage())
    assert out == "ocr text"


def test_ocr_page_handles_exception(monkeypatch):
    monkeypatch.setattr(chunking, "_OCR_IMPORT_OK", True)

    class BadPage:
        number = 2

        def get_pixmap(self, dpi):
            raise RuntimeError("boom")

    out = chunking._ocr_page(BadPage())
    assert out == ""
