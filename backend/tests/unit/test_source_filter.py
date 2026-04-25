"""Unit tests for ``app.services.source_filter``."""
from __future__ import annotations

import pytest

from app.models.schemas import SourceReference
from app.services.source_filter import SourceFilter


def _source(text: str, score: float = 0.5, name: str = "doc.pdf") -> SourceReference:
    return SourceReference(
        document_name=name,
        page=1,
        text_snippet=text,
        similarity_score=score,
        document_id="doc-1",
        chunk_index=0,
    )


class TestKeywordOverlapScore:
    def test_returns_zero_for_empty_query(self) -> None:
        f = SourceFilter()
        assert f.keyword_overlap_score("", "qualquer texto") == 0.0

    def test_full_overlap_returns_one(self) -> None:
        f = SourceFilter()
        assert f.keyword_overlap_score(
            "sífilis congênita CID", "CID-10 sífilis congênita"
        ) == pytest.approx(1.0)

    def test_partial_overlap_between_zero_and_one(self) -> None:
        f = SourceFilter()
        score = f.keyword_overlap_score(
            "sífilis congênita transmissão", "tratamento da sífilis"
        )
        assert 0.0 < score < 1.0


class TestFilter:
    def test_drops_sources_with_no_overlap_and_low_score(self) -> None:
        f = SourceFilter()
        result = f.filter(
            "sífilis", [_source("conteúdo aleatório", score=0.0)], top_k=3
        )
        assert result == []

    def test_keeps_relevant_sources(self) -> None:
        f = SourceFilter()
        sources = [
            _source("CID-10 sífilis congênita A50", score=0.4),
            _source("texto solto qualquer", score=0.0),
        ]
        result = f.filter("sífilis congênita CID", sources, top_k=3)
        assert len(result) == 1
        assert "A50" in result[0].text_snippet

    def test_fallback_returns_best_candidates_when_threshold_filters_all(self) -> None:
        f = SourceFilter(min_blended_score=0.06)
        sources = [
            _source("sífilis congênita aparece de forma marginal", score=0.02),
            _source("nota lateral sobre sífilis", score=0.01),
        ]
        result = f.filter("sífilis congênita", sources, top_k=2)
        assert result, "Fallback should keep best-ranked snippets"
        assert len(result) <= 2

    def test_deduplicates_identical_snippets(self) -> None:
        f = SourceFilter()
        snippet = "CID-10 sífilis congênita A50"
        result = f.filter(
            "sífilis congênita",
            [_source(snippet, score=0.5), _source(snippet, score=0.5)],
            top_k=5,
        )
        assert len(result) == 1

    def test_invalid_threshold_raises(self) -> None:
        with pytest.raises(ValueError):
            SourceFilter(min_blended_score=1.5)
