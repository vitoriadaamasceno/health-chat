"""Cobertura de app.services.source_filter (linhas 75 e 82)."""
import pytest

from app.models.schemas import SourceReference
from app.services.services_of_chat.source_filter import SourceFilter


def _src(text="conduta hidratação aferir", score=0.5):
    return SourceReference(document_name="d", page=1, text_snippet=text, similarity_score=score)


def test_invalid_threshold():
    with pytest.raises(ValueError):
        SourceFilter(min_blended_score=2.0)


def test_filter_dedupes_and_keeps_top_k():
    sf = SourceFilter(min_blended_score=0.0)
    s1 = _src("foo bar baz", 0.5)
    s2 = _src("foo bar baz", 0.5)  # duplicado
    s3 = _src("outro snippet completamente", 0.5)
    out = sf.filter("foo bar", [s1, s2, s3], top_k=10)
    assert len(out) == 2


def test_filter_zero_blended_score_skipped():
    sf = SourceFilter(min_blended_score=0.0)
    s = _src("xyz", 0.0)
    out = sf.filter("none-match", [s], top_k=5)
    assert out == []


def test_filter_falls_back_when_threshold_drops_all():
    sf = SourceFilter(min_blended_score=0.99)
    s = _src("foo bar baz", 0.1)
    out = sf.filter("foo", [s], top_k=2)
    assert out == [s]


def test_keyword_overlap_empty_query():
    sf = SourceFilter()
    assert sf.keyword_overlap_score("", "anything") == 0.0


def test_filter_top_k_break():
    sf = SourceFilter(min_blended_score=0.0)
    sources = [_src(f"snippet {i} foo", 0.5) for i in range(5)]
    out = sf.filter("foo", sources, top_k=2)
    assert len(out) == 2
