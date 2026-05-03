"""Formatting and rendering helpers for strict chat responses."""
from __future__ import annotations

import html
import re
from textwrap import dedent
from typing import Any

import streamlit as st

from frontend_app.config import INSUFFICIENT_RESPONSE, STRICT_BULLET_PATTERN


def sanitize_chat_response(response_text: str) -> str:
    """Keep only strict evidence bullets or an insufficiency message."""
    if not response_text:
        return INSUFFICIENT_RESPONSE

    lines = [line.strip() for line in response_text.splitlines() if line.strip()]
    bullet_lines = [line for line in lines if line.startswith("- ") and STRICT_BULLET_PATTERN.match(line)]
    if bullet_lines:
        return "\n".join(bullet_lines)

    normalized_text = response_text.lower()
    if "evidência insuficiente" in normalized_text or "não encontrei evidência suficiente" in normalized_text:
        return INSUFFICIENT_RESPONSE

    return INSUFFICIENT_RESPONSE


def is_strict_chat_response(response_text: str) -> bool:
    """Check whether the backend response is safe to display in the strict format."""
    if not response_text:
        return False

    lines = [line.strip() for line in response_text.splitlines() if line.strip()]
    bullet_lines = [line for line in lines if line.startswith("- ")]
    if bullet_lines:
        return all(STRICT_BULLET_PATTERN.match(line) for line in bullet_lines)

    normalized_text = response_text.lower().strip()
    return normalized_text == INSUFFICIENT_RESPONSE.lower() or "não encontrei evidência suficiente" in normalized_text


def sanitize_message_history(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize stored assistant messages to the strict display format."""
    sanitized_messages = []
    for message in messages:
        if message.get("role") == "assistant":
            sanitized_message = dict(message)
            sanitized_message["content"] = sanitize_chat_response(message.get("content", ""))
            sanitized_messages.append(sanitized_message)
            continue
        sanitized_messages.append(message)
    return sanitized_messages


def get_response_state(response_text: str) -> str:
    """Classify assistant response for visual emphasis."""
    normalized_text = (response_text or "").lower()
    if "evidência insuficiente" in normalized_text or "não encontrei evidência suficiente" in normalized_text:
        return "warning"
    if not is_strict_chat_response(response_text):
        return "error"
    return "normal"


def parse_strict_bullets(response_text: str) -> list[tuple[str, str]]:
    """Extract strict bullets from response, even when model returns a single line."""
    pattern = re.compile(r'-\s*(.*?)\s*\|\s*Evidência:\s*"([^"]+)"', re.IGNORECASE)
    return [(match.group(1).strip(), match.group(2).strip()) for match in pattern.finditer(response_text or "")]


def classify_bullet_section(assertion: str, evidence: str) -> str:
    """Classify bullet into a readable section for better UX."""
    text = f"{assertion} {evidence}".lower()
    conduta_tokens = {
        "conduta", "aferir", "hidrata", "encaminhar", "urgencia", "emergencia", "saturacao", "sinais vitais"
    }
    alerta_tokens = {
        "alerta", "confus", "sonol", "desmaio", "convuls", "respirat", "toracic", "rigidez", "vomit", "desidrat", "oliguria", "hipotens", "tontura", "abdominal", "piora"
    }
    if any(token in text for token in conduta_tokens):
        return "Conduta inicial"
    if any(token in text for token in alerta_tokens):
        return "Sinais de alerta"
    return "Resumo"


def render_sources_panel(sources: list[dict[str, Any]]) -> None:
    """Render evidence sources in compact, sortable cards."""
    if not sources:
        return
    ordered = sorted(
        sources,
        key=lambda source: float(source.get("similarity_score", 0.0) or 0.0),
        reverse=True,
    )
    with st.expander(f"📚 Fontes ({len(ordered)})"):
        for source in ordered:
            title = html.escape(str(source.get("document_name", "Desconhecido")))
            page = html.escape(str(source.get("page", "N/A")))
            snippet = html.escape(str(source.get("text_snippet", "")).strip())
            confidence = float(source.get("similarity_score", 0.0) or 0.0)
            st.markdown(
                dedent(
                    f"""
                    <div class="chat-source-card">
                        <div class="chat-source-header">
                            <div class="chat-source-title">{title} · Página {page}</div>
                            <div class="chat-source-confidence">{confidence:.2%}</div>
                        </div>
                        <div class="chat-source-snippet">{snippet}</div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )


def render_assistant_message(
    response_text: str,
    sources: list[dict[str, Any]],
    processing_time_ms: float = 0.0,
    confidence: float = 0.0,
    llm_provider: str | None = None,
    llm_fallback_reason: str | None = None,
) -> None:
    """Render assistant output with a visual state card."""
    state = get_response_state(response_text)
    if state == "warning":
        card_class = "chat-response-card chat-response-card--warning"
        badge_class = "chat-response-badge chat-response-badge--warning"
        badge_text = "Evidência limitada"
        title_text = "Resposta restrita por evidência"
        icon = "⚠️"
    elif state == "error":
        card_class = "chat-response-card chat-response-card--error"
        badge_class = "chat-response-badge chat-response-badge--error"
        badge_text = "Formato inválido"
        title_text = "Resposta bloqueada"
        icon = "❌"
    else:
        card_class = "chat-response-card"
        badge_class = "chat-response-badge"
        badge_text = "OK"
        title_text = "Resposta validada"
        icon = "✅"

    parsed_bullets = parse_strict_bullets(response_text)
    if parsed_bullets:
        sections = {"Sinais de alerta": [], "Conduta inicial": [], "Resumo": []}
        for assertion, evidence in parsed_bullets:
            section = classify_bullet_section(assertion, evidence)
            sections[section].append((assertion, evidence))

        body_blocks = []
        for section_name in ["Sinais de alerta", "Conduta inicial", "Resumo"]:
            items = sections[section_name]
            if not items:
                continue
            list_items = "".join(
                f'<li class="chat-bullet-item"><strong>{html.escape(assertion)}</strong><span class="chat-evidence-inline"> | Evidência: "{html.escape(evidence)}"</span></li>'
                for assertion, evidence in items
            )
            body_blocks.append(
                f'<div class="chat-section"><div class="chat-section-title">{html.escape(section_name)}</div><ul class="chat-bullet-list">{list_items}</ul></div>'
            )
        safe_response = "".join(body_blocks)
    else:
        safe_response = html.escape(response_text).replace("\n", "<br>")

    provider_label = "OpenAI" if llm_provider == "openai" else "Ollama" if llm_provider == "ollama" else "N/D"
    fallback_suffix = f" | Fallback: {html.escape(llm_fallback_reason)}" if llm_fallback_reason else ""

    st.markdown(
        dedent(
            f"""
            <div class="{card_class}">
                <div class="chat-response-header">
                    <div class="chat-response-title">{icon}<span>{title_text}</span></div>
                    <span class="{badge_class}">{badge_text}</span>
                </div>
                <div class="chat-response-body">{safe_response}</div>
                <div class="chat-response-caption">⏱️ Processado em {processing_time_ms:.0f}ms | Confiança: {confidence:.2%} | Provider: {provider_label}{fallback_suffix}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    if sources:
        render_sources_panel(sources)
