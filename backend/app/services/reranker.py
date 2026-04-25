"""Optional cross-encoder reranker.

Activates only when ``sentence_transformers`` is installed and
``settings.reranker_enabled`` is true. Falls back to a no-op when the
dependency is unavailable, keeping the Docker image lean by default.
"""
from __future__ import annotations

import logging
from typing import Iterable, List

from app.config import settings
from app.models.schemas import SourceReference

logger = logging.getLogger(__name__)


class _NullReranker:
    name = "none"
    available = False

    def rerank(
        self, query: str, sources: List[SourceReference]
    ) -> List[SourceReference]:  # noqa: D401
        return sources


class _CrossEncoderReranker:
    name = "cross-encoder"
    available = True

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import CrossEncoder  # type: ignore[import-not-found]

        self._model = CrossEncoder(model_name)

    def rerank(
        self, query: str, sources: List[SourceReference]
    ) -> List[SourceReference]:
        if not sources:
            return sources
        pairs: Iterable[tuple[str, str]] = ((query, s.text_snippet) for s in sources)
        try:
            scores = self._model.predict(list(pairs))
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Cross-encoder rerank failed, keeping original order: %s", exc
            )
            return sources
        ranked = sorted(
            zip(sources, scores), key=lambda item: float(item[1]), reverse=True
        )
        result = []
        for source, score in ranked:
            source.similarity_score = float(score)
            result.append(source)
        return result


def build_reranker():
    """Construct the configured reranker, falling back to no-op when unavailable."""
    if not getattr(settings, "reranker_enabled", False):
        return _NullReranker()
    try:
        return _CrossEncoderReranker(settings.reranker_model)
    except Exception as exc:  # noqa: BLE001
        logger.info(
            "Cross-encoder reranker unavailable (%s); falling back to no-op",
            exc,
        )
        return _NullReranker()
