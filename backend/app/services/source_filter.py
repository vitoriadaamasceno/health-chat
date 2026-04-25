"""Source filtering and ranking helpers used by the chat pipeline.

Single Responsibility: given a query and a list of candidate
:class:`SourceReference` entries, drop irrelevant or duplicated ones and
keep at most ``top_k`` of the best.

The behaviour is intentionally conservative to avoid false negatives: if
thresholding would discard every candidate, the best-ranked snippets are
returned anyway so that downstream groundedness checks can decide.
"""
from __future__ import annotations

import re
from typing import Iterable

from app.models.schemas import SourceReference


class SourceFilter:
    """Filter and re-rank retrieved sources for a given query."""

    def __init__(
        self,
        min_blended_score: float = 0.06,
        vector_weight: float = 0.6,
        lexical_weight: float = 0.4,
    ) -> None:
        if not 0.0 <= min_blended_score <= 1.0:
            raise ValueError("min_blended_score must be in [0, 1]")
        self._min_blended_score = min_blended_score
        self._vector_weight = vector_weight
        self._lexical_weight = lexical_weight

    def keyword_overlap_score(self, query: str, text: str) -> float:
        query_terms = {
            term
            for term in re.findall(r"\w+", (query or "").lower(), flags=re.UNICODE)
            if len(term) > 2
        }
        if not query_terms:
            return 0.0
        text_terms = set(re.findall(r"\w+", (text or "").lower(), flags=re.UNICODE))
        overlap = len(query_terms.intersection(text_terms))
        return overlap / max(1, len(query_terms))

    def normalize_snippet(self, text: str) -> str:
        return re.sub(r"\s+", " ", (text or "").strip().lower())

    def filter(
        self,
        query: str,
        sources: Iterable[SourceReference],
        top_k: int,
    ) -> list[SourceReference]:
        ranked: list[tuple[float, SourceReference]] = []
        for source in sources:
            lexical = self.keyword_overlap_score(query, source.text_snippet)
            blended = (self._vector_weight * float(source.similarity_score)) + (
                self._lexical_weight * lexical
            )
            if blended <= 0:
                continue
            source.similarity_score = blended
            ranked.append((blended, source))

        ranked.sort(key=lambda item: item[0], reverse=True)

        filtered: list[SourceReference] = []
        seen: set[str] = set()
        for score, source in ranked:
            normalised = self.normalize_snippet(source.text_snippet)
            if normalised in seen:
                continue
            if score < self._min_blended_score:
                continue
            seen.add(normalised)
            filtered.append(source)
            if len(filtered) >= top_k:
                break

        if not filtered and ranked:
            return [source for _, source in ranked[:top_k]]
        return filtered
