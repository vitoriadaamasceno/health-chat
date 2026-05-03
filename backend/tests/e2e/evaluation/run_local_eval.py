"""Lightweight local evaluation runner.

Usage:
  python -m evaluation.run_local_eval

This is intentionally simple and dependency-light; it computes keyword coverage
as a smoke metric while a full Ragas/DeepEval pipeline is not wired yet.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.services.rag.chunking import process_pdf_bytes
from app.services.rag.embeddings import build_embedding_provider
from app.services.rag.rag_service import RAGService


def _resolve_fixture_path() -> Path:
    backend_root = Path(__file__).resolve().parents[1]
    repo_root = backend_root.parent
    candidates = [
        Path(__file__).with_name("protocolo_eval_fixture.txt"),
        backend_root / "protocolo_febre_alta_teste.pdf",
        backend_root / "guia-vigilancia-saude.pdf",
        repo_root / "protocolo_febre_alta_teste.pdf",
        repo_root / "guia-vigilancia-saude.pdf",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        "Nenhum PDF de fixture encontrado para o eval local. "
        "Esperado um dos arquivos: protocolo_febre_alta_teste.pdf, guia-vigilancia-saude.pdf"
    )


def _retrieve_context(question: str, chunks: list[dict], rag: RAGService, top_k: int = 3) -> list[str]:
    ranked: list[tuple[float, str]] = []
    for chunk in chunks:
        text = (chunk.get("text") or "").strip()
        if not text:
            continue
        score = rag._lexical_relevance_score(question, text)
        if score <= 0:
            continue
        ranked.append((score, text))

    ranked.sort(key=lambda item: item[0], reverse=True)
    contexts = [text for _, text in ranked[:top_k]]
    if contexts:
        return contexts

    return [chunk["text"] for chunk in chunks[:top_k] if chunk.get("text")]


def _load_fixture_chunks(fixture_path: Path) -> list[dict]:
    if fixture_path.suffix.lower() == ".txt":
        text = fixture_path.read_text(encoding="utf-8")
        paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
        return [
            {"chunk_index": index, "text": paragraph, "page_number": 1}
            for index, paragraph in enumerate(paragraphs)
        ]

    fixture_bytes = fixture_path.read_bytes()
    chunks, _ = process_pdf_bytes(fixture_bytes)
    return chunks


def keyword_coverage(answer: str, expected_keywords: list[str]) -> float:
    if not expected_keywords:
        return 0.0
    answer_lower = (answer or "").lower()
    hits = sum(1 for kw in expected_keywords if kw.lower() in answer_lower)
    return hits / len(expected_keywords)


def main() -> None:
    dataset_path = Path(__file__).with_name("golden_set.json")
    rows = json.loads(dataset_path.read_text(encoding="utf-8"))
    fixture_path = _resolve_fixture_path()
    chunks = _load_fixture_chunks(fixture_path)

    rag = RAGService(embedding_provider=build_embedding_provider())

    total = 0.0
    for row in rows:
        question = row["question"]
        context = _retrieve_context(question, chunks, rag)
        answer = asyncio.run(
            rag.generate_response(
                query=question,
                context=context,
                use_ollama=False,
                strict_mode=False,
            )
        )
        score_text = "\n".join([answer, *context])
        coverage = keyword_coverage(score_text, row.get("expected_keywords") or [])
        total += coverage
        print(
            f"{row['id']}: coverage={coverage:.2f} | context_chunks={len(context)} | question={question}"
        )

    avg = total / max(1, len(rows))
    print(f"\nAverage keyword coverage: {avg:.2f}")


if __name__ == "__main__":
    main()
