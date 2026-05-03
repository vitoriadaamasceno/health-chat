"""Cobertura de app.services.reranker."""
from app.models.schemas import SourceReference
from app.services.services_of_chat import reranker as reranker_module


def _make_source(text="hello", score=0.5):
    return SourceReference(document_name="d", page=1, text_snippet=text, similarity_score=score)


def test_null_reranker_returns_input():
    nr = reranker_module._NullReranker()
    sources = [_make_source()]
    assert nr.rerank("q", sources) is sources
    assert nr.available is False


def test_build_reranker_disabled(monkeypatch):
    monkeypatch.setattr(reranker_module.settings, "reranker_enabled", False)
    r = reranker_module.build_reranker()
    assert isinstance(r, reranker_module._NullReranker)


def test_build_reranker_enabled_unavailable(monkeypatch):
    """Cross-encoder não está instalado por padrão -> cai no NullReranker."""
    monkeypatch.setattr(reranker_module.settings, "reranker_enabled", True)
    r = reranker_module.build_reranker()
    assert isinstance(r, reranker_module._NullReranker)


def test_cross_encoder_rerank_success(monkeypatch):
    class FakeCross:
        def __init__(self, *a, **k):
            pass

        def predict(self, pairs):
            return [0.9, 0.1]

    import sys
    import types

    fake_module = types.ModuleType("sentence_transformers")
    fake_module.CrossEncoder = FakeCross
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)

    cer = reranker_module._CrossEncoderReranker("model")
    src1 = _make_source("foo", 0.1)
    src2 = _make_source("bar", 0.2)
    out = cer.rerank("q", [src1, src2])
    assert out[0].similarity_score == 0.9
    assert out[1].similarity_score == 0.1


def test_cross_encoder_rerank_empty(monkeypatch):
    class FakeCross:
        def __init__(self, *a, **k):
            pass

    import sys
    import types

    fake_module = types.ModuleType("sentence_transformers")
    fake_module.CrossEncoder = FakeCross
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)

    cer = reranker_module._CrossEncoderReranker("m")
    assert cer.rerank("q", []) == []


def test_cross_encoder_rerank_predict_failure(monkeypatch):
    class FakeCross:
        def __init__(self, *a, **k):
            pass

        def predict(self, pairs):
            raise RuntimeError("nope")

    import sys
    import types

    fake_module = types.ModuleType("sentence_transformers")
    fake_module.CrossEncoder = FakeCross
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)

    cer = reranker_module._CrossEncoderReranker("m")
    sources = [_make_source()]
    assert cer.rerank("q", sources) is sources


def test_build_reranker_uses_crossencoder(monkeypatch):
    class FakeCross:
        def __init__(self, *a, **k):
            pass

        def predict(self, pairs):
            return []

    import sys
    import types

    fake_module = types.ModuleType("sentence_transformers")
    fake_module.CrossEncoder = FakeCross
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)
    monkeypatch.setattr(reranker_module.settings, "reranker_enabled", True)

    r = reranker_module.build_reranker()
    assert isinstance(r, reranker_module._CrossEncoderReranker)
