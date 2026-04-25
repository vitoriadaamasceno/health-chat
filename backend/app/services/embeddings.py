"""
Embedding providers abstraction.

Supports:
- OpenAI (text-embedding-3-small / -large)
- Ollama (nomic-embed-text, bge-m3, mxbai-embed-large, ...)
- Hash (deterministic local fallback for tests/dev — NO semantics)

Configured via app.config.settings.embedding_provider:
    "auto"   -> OpenAI if key present, else Ollama, else Hash
    "openai" -> OpenAI (raises if key missing -> falls back)
    "ollama" -> Ollama (falls back to Hash if unreachable)
    "hash"   -> Hash (deterministic, low quality)
"""
from __future__ import annotations

import hashlib
import logging
import math
from abc import ABC, abstractmethod
from collections import OrderedDict
from typing import List, Sequence

import requests
from openai import OpenAI

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingProvider(ABC):
    """Abstract embedding provider."""

    name: str
    dim: int

    @abstractmethod
    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        """Embed a batch of texts."""

    def embed_one(self, text: str) -> List[float]:
        return self.embed([text])[0]


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """OpenAI embeddings (default: text-embedding-3-small, dim=1536)."""

    _MODEL_DIMS = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536,
    }

    def __init__(self, api_key: str, model: str):
        self._client = OpenAI(api_key=api_key)
        self._model = model
        self.name = f"openai:{model}"
        self.dim = self._MODEL_DIMS.get(model, 1536)
        self._cache: OrderedDict[str, List[float]] = OrderedDict()

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        if not texts:
            return []
        vectors: List[List[float]] = []
        missing_indices: List[int] = []
        missing_texts: List[str] = []
        for idx, text in enumerate(texts):
            cached = self._cache_get(text)
            if cached is None:
                missing_indices.append(idx)
                missing_texts.append(text)
                vectors.append([])
            else:
                vectors.append(cached)

        if missing_texts:
            response = self._client.embeddings.create(
                model=self._model, input=missing_texts
            )
            missing_vectors = [item.embedding for item in response.data]
            for idx, vector in zip(missing_indices, missing_vectors):
                vectors[idx] = vector
                self._cache_set(texts[idx], vector)

        if vectors and self.dim != len(vectors[0]):
            self.dim = len(vectors[0])
        return vectors

    def _cache_get(self, text: str) -> List[float] | None:
        key = (text or "").strip()
        value = self._cache.get(key)
        if value is None:
            return None
        self._cache.move_to_end(key)
        return value

    def _cache_set(self, text: str, vector: List[float]) -> None:
        key = (text or "").strip()
        self._cache[key] = vector
        self._cache.move_to_end(key)
        while len(self._cache) > settings.embedding_cache_size:
            self._cache.popitem(last=False)


class OllamaEmbeddingProvider(EmbeddingProvider):
    """Ollama embeddings via /api/embeddings."""

    _DEFAULT_DIMS = {
        "nomic-embed-text": 768,
        "bge-m3": 1024,
        "mxbai-embed-large": 1024,
    }

    def __init__(self, base_url: str, model: str):
        self._base = base_url.rstrip("/")
        self._model = model
        self.name = f"ollama:{model}"
        self.dim = self._DEFAULT_DIMS.get(model.split(":")[0], 768)
        self._cache: OrderedDict[str, List[float]] = OrderedDict()

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        vectors: List[List[float]] = []
        for text in texts:
            cached = self._cache_get(text)
            if cached is not None:
                vectors.append(cached)
                continue
            response = requests.post(
                f"{self._base}/api/embeddings",
                json={"model": self._model, "prompt": text},
                timeout=60,
            )
            response.raise_for_status()
            payload = response.json()
            embedding = payload.get("embedding") or []
            if not embedding:
                raise RuntimeError(
                    f"Ollama returned empty embedding for model {self._model}"
                )
            self._cache_set(text, embedding)
            vectors.append(embedding)
        if vectors and self.dim != len(vectors[0]):
            self.dim = len(vectors[0])
        return vectors

    def _cache_get(self, text: str) -> List[float] | None:
        key = (text or "").strip()
        value = self._cache.get(key)
        if value is None:
            return None
        self._cache.move_to_end(key)
        return value

    def _cache_set(self, text: str, vector: List[float]) -> None:
        key = (text or "").strip()
        self._cache[key] = vector
        self._cache.move_to_end(key)
        while len(self._cache) > settings.embedding_cache_size:
            self._cache.popitem(last=False)


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic SHA-based fallback. NO semantics — for tests/dev only."""

    def __init__(self, dim: int = 256):
        self.dim = dim
        self.name = f"hash:{dim}"

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        return [self._hash_embedding(text) for text in texts]

    def _hash_embedding(self, text: str) -> List[float]:
        vector = [0.0] * self.dim
        tokens = (text or "").lower().split()
        if not tokens:
            return vector
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[idx] += sign
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


def _probe_ollama(base_url: str) -> bool:
    try:
        response = requests.get(f"{base_url.rstrip('/')}/api/tags", timeout=2)
        return response.ok
    except Exception:
        return False


def build_embedding_provider() -> EmbeddingProvider:
    """Build the configured embedding provider, with graceful fallback."""
    requested = (settings.embedding_provider or "auto").lower()

    def try_openai() -> EmbeddingProvider | None:
        if not settings.openai_api_key:
            return None
        try:
            provider = OpenAIEmbeddingProvider(
                api_key=settings.openai_api_key,
                model=settings.openai_embedding_model,
            )
            logger.info(
                "Embedding provider initialized: %s (dim=%s)",
                provider.name,
                provider.dim,
            )
            return provider
        except Exception as exc:
            logger.warning("Failed to initialize OpenAI embeddings: %s", exc)
            return None

    def try_ollama() -> EmbeddingProvider | None:
        if not _probe_ollama(settings.ollama_base_url):
            logger.warning("Ollama unreachable at %s", settings.ollama_base_url)
            return None
        try:
            provider = OllamaEmbeddingProvider(
                base_url=settings.ollama_base_url,
                model=settings.ollama_embedding_model,
            )
            logger.info(
                "Embedding provider initialized: %s (dim=%s)",
                provider.name,
                provider.dim,
            )
            return provider
        except Exception as exc:
            logger.warning("Failed to initialize Ollama embeddings: %s", exc)
            return None

    if requested == "openai":
        provider = try_openai()
        if provider:
            return provider
    elif requested == "ollama":
        provider = try_ollama()
        if provider:
            return provider
    elif requested == "hash":
        pass
    else:  # auto
        for builder in (try_openai, try_ollama):
            provider = builder()
            if provider:
                return provider

    logger.warning(
        "Falling back to HashEmbeddingProvider (NO semantic search). "
        "Configure OPENAI_API_KEY or run Ollama with %s.",
        settings.ollama_embedding_model,
    )
    return HashEmbeddingProvider(dim=settings.hash_embedding_dim)
