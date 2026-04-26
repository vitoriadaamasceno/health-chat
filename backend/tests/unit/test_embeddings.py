"""Cobertura de app.services.embeddings."""
from unittest.mock import MagicMock, patch

import pytest

from app.services import embeddings as emb_module
from app.services.embeddings import (
    HashEmbeddingProvider,
    OllamaEmbeddingProvider,
    OpenAIEmbeddingProvider,
    _probe_ollama,
    build_embedding_provider,
)


# --- Hash provider ---
class TestHash:
    def test_embed_empty_text(self):
        p = HashEmbeddingProvider(dim=64)
        v = p.embed_one("")
        assert len(v) == 64
        assert all(x == 0.0 for x in v)

    def test_embed_text_normalized(self):
        p = HashEmbeddingProvider(dim=32)
        v = p.embed_one("hello world")
        assert len(v) == 32
        norm = sum(x * x for x in v) ** 0.5
        assert abs(norm - 1.0) < 1e-6


# --- OpenAI provider ---
class TestOpenAI:
    def _provider(self):
        with patch("app.services.embeddings.OpenAI") as fake:
            client = MagicMock()
            fake.return_value = client
            p = OpenAIEmbeddingProvider(api_key="sk", model="text-embedding-3-small")
            return p, client

    def test_embed_empty(self):
        p, _ = self._provider()
        assert p.embed([]) == []

    def test_embed_with_cache(self):
        p, client = self._provider()
        item = MagicMock()
        item.embedding = [0.1] * 1536
        client.embeddings.create.return_value = MagicMock(data=[item, item])
        out1 = p.embed(["a", "b"])
        assert client.embeddings.create.call_count == 1
        # 2ª chamada vem do cache
        out2 = p.embed(["a"])
        assert client.embeddings.create.call_count == 1
        assert out1[0] == out2[0]

    def test_embed_updates_dim(self):
        p, client = self._provider()
        item = MagicMock()
        item.embedding = [0.1] * 8
        client.embeddings.create.return_value = MagicMock(data=[item])
        p.embed(["x"])
        assert p.dim == 8

    def test_cache_eviction(self, monkeypatch):
        p, client = self._provider()
        monkeypatch.setattr(emb_module.settings, "embedding_cache_size", 1)
        item = MagicMock()
        item.embedding = [0.1] * 4
        client.embeddings.create.return_value = MagicMock(data=[item])
        p.embed(["a"])
        client.embeddings.create.return_value = MagicMock(data=[item])
        p.embed(["b"])
        assert len(p._cache) == 1


# --- Ollama provider ---
class TestOllama:
    def test_embed_success(self, monkeypatch):
        p = OllamaEmbeddingProvider("http://x:1234/", "nomic-embed-text")
        fake_resp = MagicMock()
        fake_resp.json.return_value = {"embedding": [0.1] * 768}
        monkeypatch.setattr(
            emb_module.requests, "post", MagicMock(return_value=fake_resp)
        )
        out = p.embed(["hello"])
        assert len(out[0]) == 768

    def test_embed_with_cache(self, monkeypatch):
        p = OllamaEmbeddingProvider("http://x:1234", "nomic-embed-text")
        fake_resp = MagicMock()
        fake_resp.json.return_value = {"embedding": [0.1] * 4}
        post_mock = MagicMock(return_value=fake_resp)
        monkeypatch.setattr(emb_module.requests, "post", post_mock)
        p.embed(["x"])
        p.embed(["x"])
        assert post_mock.call_count == 1

    def test_embed_empty_returned(self, monkeypatch):
        p = OllamaEmbeddingProvider("http://x:1234", "nomic-embed-text")
        fake_resp = MagicMock()
        fake_resp.json.return_value = {"embedding": []}
        monkeypatch.setattr(
            emb_module.requests, "post", MagicMock(return_value=fake_resp)
        )
        with pytest.raises(RuntimeError):
            p.embed(["x"])

    def test_cache_eviction(self, monkeypatch):
        p = OllamaEmbeddingProvider("http://x:1234", "nomic-embed-text")
        monkeypatch.setattr(emb_module.settings, "embedding_cache_size", 1)
        fake_resp = MagicMock()
        fake_resp.json.return_value = {"embedding": [0.1] * 2}
        monkeypatch.setattr(
            emb_module.requests, "post", MagicMock(return_value=fake_resp)
        )
        p.embed(["a"])
        p.embed(["b"])
        assert len(p._cache) == 1


# --- _probe_ollama ---
def test_probe_ollama_ok(monkeypatch):
    fake = MagicMock(ok=True)
    monkeypatch.setattr(emb_module.requests, "get", MagicMock(return_value=fake))
    assert _probe_ollama("http://x") is True


def test_probe_ollama_fail(monkeypatch):
    monkeypatch.setattr(
        emb_module.requests,
        "get",
        MagicMock(side_effect=RuntimeError("nope")),
    )
    assert _probe_ollama("http://x") is False


# --- build_embedding_provider ---
def test_build_openai_success(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "openai_api_key", "sk")
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "openai")
    monkeypatch.setattr(emb_module, "OpenAI", MagicMock(return_value=MagicMock()))
    p = build_embedding_provider()
    assert "openai" in p.name


def test_build_openai_failure_falls_back_to_hash(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "openai_api_key", "sk")
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "openai")
    monkeypatch.setattr(emb_module, "OpenAI", MagicMock(side_effect=RuntimeError("x")))
    p = build_embedding_provider()
    assert isinstance(p, HashEmbeddingProvider)


def test_build_openai_no_key_falls_back(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "openai_api_key", None)
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "openai")
    p = build_embedding_provider()
    assert isinstance(p, HashEmbeddingProvider)


def test_build_ollama_success(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "ollama")
    monkeypatch.setattr(emb_module, "_probe_ollama", lambda url: True)
    p = build_embedding_provider()
    assert "ollama" in p.name


def test_build_ollama_unreachable_falls_back(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "ollama")
    monkeypatch.setattr(emb_module, "_probe_ollama", lambda url: False)
    p = build_embedding_provider()
    assert isinstance(p, HashEmbeddingProvider)


def test_build_ollama_init_failure(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "ollama")
    monkeypatch.setattr(emb_module, "_probe_ollama", lambda url: True)

    def bad_init(*a, **k):
        raise RuntimeError("no")

    monkeypatch.setattr(emb_module, "OllamaEmbeddingProvider", bad_init)
    p = build_embedding_provider()
    assert isinstance(p, HashEmbeddingProvider)


def test_build_hash_explicit(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "hash")
    p = build_embedding_provider()
    assert isinstance(p, HashEmbeddingProvider)


def test_build_auto_fallback(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "auto")
    monkeypatch.setattr(emb_module.settings, "openai_api_key", None)
    monkeypatch.setattr(emb_module, "_probe_ollama", lambda url: False)
    p = build_embedding_provider()
    assert isinstance(p, HashEmbeddingProvider)


def test_build_auto_uses_openai(monkeypatch):
    monkeypatch.setattr(emb_module.settings, "embedding_provider", "auto")
    monkeypatch.setattr(emb_module.settings, "openai_api_key", "sk")
    monkeypatch.setattr(emb_module, "OpenAI", MagicMock(return_value=MagicMock()))
    p = build_embedding_provider()
    assert "openai" in p.name
