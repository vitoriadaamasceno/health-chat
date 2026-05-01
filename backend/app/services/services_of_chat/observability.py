"""Lightweight LLM observability layer.

Provides a structured tracing helper for RAG pipeline steps. The implementation
keeps zero external dependencies by default and emits JSON-shaped logs that can
be ingested by Langfuse, Phoenix or any log aggregator.

Usage:

    from app.services.services_of_chat.observability import trace_step

    with trace_step("retrieve", query=q, top_k=5) as span:
        sources = retrieve(...)
        span.set_output(count=len(sources))
"""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator

logger = logging.getLogger("app.observability")

_current_trace_id: ContextVar[str | None] = ContextVar("rag_trace_id", default=None)


class _Span:
    """Mutable span that records step output once known."""

    __slots__ = ("name", "trace_id", "started_at", "_output")

    def __init__(self, name: str, trace_id: str) -> None:
        self.name = name
        self.trace_id = trace_id
        self.started_at = time.time()
        self._output: dict[str, Any] = {}

    def set_output(self, **fields: Any) -> None:
        self._output.update(fields)


@contextmanager
def trace_step(name: str, **inputs: Any) -> Iterator[_Span]:
    """Emit a structured trace event around a pipeline step."""
    trace_id = _current_trace_id.get() or uuid.uuid4().hex
    token = _current_trace_id.set(trace_id)
    span = _Span(name=name, trace_id=trace_id)
    try:
        yield span
    except Exception as exc:  # noqa: BLE001 - re-raised after logging
        duration_ms = (time.time() - span.started_at) * 1000
        logger.error(
            "rag_trace step=%s trace_id=%s status=error duration_ms=%.1f inputs=%s error=%s",
            name,
            trace_id,
            duration_ms,
            _safe_repr(inputs),
            exc,
        )
        raise
    else:
        duration_ms = (time.time() - span.started_at) * 1000
        logger.info(
            "rag_trace step=%s trace_id=%s status=ok duration_ms=%.1f inputs=%s outputs=%s",
            name,
            trace_id,
            duration_ms,
            _safe_repr(inputs),
            _safe_repr(span._output),
        )
    finally:
        _current_trace_id.reset(token)


def current_trace_id() -> str | None:
    return _current_trace_id.get()


def _safe_repr(payload: dict[str, Any]) -> dict[str, Any]:
    """Truncate noisy values so trace lines remain log-friendly."""
    safe: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, str) and len(value) > 160:
            safe[key] = value[:157] + "..."
        else:
            safe[key] = value
    return safe
