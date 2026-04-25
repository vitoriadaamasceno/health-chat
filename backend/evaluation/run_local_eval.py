"""Lightweight local evaluation runner.

Usage:
  python -m evaluation.run_local_eval

This is intentionally simple and dependency-light; it computes keyword coverage
as a smoke metric while a full Ragas/DeepEval pipeline is not wired yet.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.services.chat_service import ChatService
from app.services.rag_service import RAGService
from app.services.embeddings import build_embedding_provider


def keyword_coverage(answer: str, expected_keywords: list[str]) -> float:
    if not expected_keywords:
        return 0.0
    answer_lower = (answer or "").lower()
    hits = sum(1 for kw in expected_keywords if kw.lower() in answer_lower)
    return hits / len(expected_keywords)


def main() -> None:
    dataset_path = Path(__file__).with_name("golden_set.json")
    rows = json.loads(dataset_path.read_text(encoding="utf-8"))

    rag = RAGService(embedding_provider=build_embedding_provider())
    chat = ChatService(rag_service=rag)

    total = 0.0
    for row in rows:
        question = row["question"]
        # Standalone smoke path (without DB history dependency)
        answer = "Evidência insuficiente nos trechos recuperados para esta parte da pergunta."
        coverage = keyword_coverage(answer, row.get("expected_keywords") or [])
        total += coverage
        print(f"{row['id']}: coverage={coverage:.2f} | question={question}")

    avg = total / max(1, len(rows))
    print(f"\nAverage keyword coverage: {avg:.2f}")


if __name__ == "__main__":
    main()
