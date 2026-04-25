"""
PDF chunking pipeline.

- Extracts per-page text with PyMuPDF.
- Falls back to OCR (Tesseract via pytesseract) when a page has no extractable text
  AND OCR is enabled in settings.
- Splits page text using LangChain RecursiveCharacterTextSplitter, preserving
  page metadata.
"""
from __future__ import annotations

import io
import logging
from typing import List, Tuple

import fitz
from langchain.text_splitter import RecursiveCharacterTextSplitter

from app.config import settings

logger = logging.getLogger(__name__)

try:  # OCR is optional; degrade gracefully if dependencies are missing.
    import pytesseract
    from PIL import Image

    _OCR_IMPORT_OK = True
except Exception as _ocr_exc:  # pragma: no cover - import-time guard
    _OCR_IMPORT_OK = False
    logger.info(
        "OCR dependencies unavailable (%s); PDFs without text will be skipped", _ocr_exc
    )


def _ocr_page(page: "fitz.Page") -> str:
    if not _OCR_IMPORT_OK:
        return ""
    try:
        pix = page.get_pixmap(dpi=200)
        image = Image.open(io.BytesIO(pix.tobytes("png")))
        return pytesseract.image_to_string(image, lang=settings.ocr_language) or ""
    except Exception as exc:
        logger.warning("OCR failed on page %s: %s", page.number, exc)
        return ""


def extract_pages_text(file_bytes: bytes) -> Tuple[List[str], int]:
    """Extract per-page text. Uses OCR fallback for pages with no embedded text."""
    pages_text: List[str] = []
    with fitz.open(stream=file_bytes, filetype="pdf") as pdf:
        page_count = len(pdf)
        for page in pdf:
            text = (page.get_text("text") or "").strip()
            if not text and settings.enable_ocr:
                text = _ocr_page(page).strip()
            pages_text.append(text)
    return pages_text, page_count


def split_pages_into_chunks(pages_text: List[str]) -> List[dict]:
    """Split per-page text into overlapping chunks while preserving page numbers."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""],
        length_function=len,
    )
    chunks: List[dict] = []
    for page_number, page_text in enumerate(pages_text, start=1):
        if not page_text:
            continue
        for piece in splitter.split_text(page_text):
            piece = piece.strip()
            if not piece:
                continue
            chunks.append(
                {
                    "chunk_index": len(chunks),
                    "text": piece,
                    "page_number": page_number,
                }
            )
    return chunks


def process_pdf_bytes(file_bytes: bytes) -> Tuple[List[dict], int]:
    """End-to-end: extract text + chunk. Returns (chunks, page_count)."""
    pages_text, page_count = extract_pages_text(file_bytes)
    chunks = split_pages_into_chunks(pages_text)
    return chunks, page_count
