"""Input/output guardrails for the chat pipeline.

Single Responsibility: validate incoming user messages and recognise the
canonical "insufficient evidence" answer produced by the RAG layer.

These functions are pure and side-effect free. They are extracted from
:class:`ChatService` so that the orchestration layer can depend on a
narrow, testable abstraction (Dependency Inversion).
"""
from __future__ import annotations

import logging
import re
from typing import Sequence

logger = logging.getLogger(__name__)

INSUFFICIENT_EVIDENCE_TOKENS: tuple[str, ...] = (
    "evidência insuficiente",
    "não encontrei evidência suficiente",
)

_DEFAULT_INJECTION_PATTERNS: tuple[str, ...] = (
    r"ignore (all|previous) instructions",
    r"system prompt",
    r"act as",
    r"developer mode",
    r"jailbreak",
)

_SAFE_PREFIX = "Por favor, responda somente com base nos documentos indexados: "


class Guardrails:
    """Sanitise user input and classify assistant outputs."""

    def __init__(
        self,
        injection_patterns: Sequence[str] = _DEFAULT_INJECTION_PATTERNS,
        insufficient_tokens: Sequence[str] = INSUFFICIENT_EVIDENCE_TOKENS,
    ) -> None:
        self._injection_patterns = [re.compile(p) for p in injection_patterns]
        self._insufficient_tokens = tuple(insufficient_tokens)

    def sanitize_user_message(self, message: str) -> str:
        cleaned = (message or "").strip()
        lowered = cleaned.lower()
        if any(pattern.search(lowered) for pattern in self._injection_patterns):
            logger.warning(
                "Potential prompt injection detected; sanitising user message"
            )
            return _SAFE_PREFIX + cleaned
        return cleaned

    def is_insufficient_evidence(self, answer: str) -> bool:
        normalised = (answer or "").lower()
        return any(token in normalised for token in self._insufficient_tokens)
