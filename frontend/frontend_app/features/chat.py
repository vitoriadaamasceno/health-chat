"""Chat feature module for the Streamlit frontend."""
from __future__ import annotations

from typing import Any

import streamlit as st

from frontend_app.config import detect_available_llm_options
from frontend_app.services.api_client import ApiClient, FrontendApiError
from frontend_app.ui.chat_presenters import (
    is_strict_chat_response,
    render_assistant_message,
    render_sources_panel,
    sanitize_chat_response,
    sanitize_message_history,
)
from frontend_app.ui.stream_renderer import render_token_stream
from frontend_app.ui.theme import show_toast


def render_chat_interface(api_client: ApiClient) -> None:
    """Render the complete chat interaction flow."""
    st.subheader("💬 Chat com Assistente de Saúde")
    _render_llm_diagnostic_banner(api_client)

    st.session_state.messages = sanitize_message_history(st.session_state.messages)

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                render_assistant_message(
                    message["content"],
                    message.get("sources", []),
                    message.get("processing_time_ms", 0.0),
                    message.get("confidence", 0.0),
                    message.get("llm_provider"),
                    message.get("llm_fallback_reason"),
                )
            else:
                st.write(message["content"])

    is_submitting = bool(st.session_state.get("chat_submitting", False))
    with st.form("chat_composer_form", clear_on_submit=True):
        composer_col_input, composer_col_button = st.columns([0.84, 0.16])
        with composer_col_input:
            user_input = st.text_input(
                "Digite sua pergunta sobre saúde...",
                key="chat_draft_message",
                label_visibility="collapsed",
                placeholder="Digite sua pergunta sobre saúde...",
            )
        with composer_col_button:
            send_clicked = st.form_submit_button(
                "Enviar", use_container_width=True, disabled=is_submitting
            )

    if not send_clicked:
        return

    user_input = (user_input or "").strip()
    if not user_input:
        show_toast("Digite uma mensagem antes de enviar.", "warning")
        return

    st.session_state.chat_submitting = True
    st.session_state.messages.append({"role": "user", "content": user_input})
    show_toast("Mensagem enviada. Processando resposta...", "info")

    with st.chat_message("user"):
        st.write(user_input)

    try:
        _handle_chat_response(api_client, user_input)
    finally:
        st.session_state.chat_submitting = False


def _resolve_runtime_llm_status(api_client: ApiClient) -> dict[str, Any]:
    cached = st.session_state.get("llm_runtime_status")
    if isinstance(cached, dict):
        return cached

    status = api_client.get_runtime_llm_status()
    st.session_state.llm_runtime_status = status
    return status


def _render_llm_diagnostic_banner(api_client: ApiClient) -> None:
    options = detect_available_llm_options()
    provider_labels = [label for label, _ in options]
    runtime_status = _resolve_runtime_llm_status(api_client)
    openai_valid = bool(runtime_status.get("openai_valid"))
    health_unavailable = bool(runtime_status.get("health_unavailable"))

    if health_unavailable:
        st.warning("Nao foi possivel validar a OpenAI no backend. Ollama sera usado automaticamente.")
    elif openai_valid:
        st.success("OpenAI validada no healthcheck: provider primario para as respostas desta tela.")
        st.caption("Fallback automatico ativo: em caso de erro na OpenAI, a aplicacao usa Ollama.")
    else:
        st.info("OpenAI indisponivel ou invalida no healthcheck. Ollama esta ativo como provider principal.")

    st.caption(
        " | ".join(
            [
                f"Provider primario: {'OpenAI' if openai_valid else 'Ollama'}",
                "Fallback: Ollama",
                f"Detectados: {', '.join(provider_labels)}",
            ]
        )
    )


def _handle_chat_response(api_client: ApiClient, user_input: str) -> None:
    use_stream = st.session_state.get("use_stream", True)
    try:
        payload = {
            "message": user_input,
            "conversation_id": st.session_state.conversation_id,
        }
        if use_stream:
            _handle_stream_response(api_client, payload)
        else:
            with st.spinner("🔍 Buscando informações..."):
                data = api_client.send_chat_message(payload)
                _validate_and_render_response(data)
    except FrontendApiError as exc:
        show_toast(f"Erro ao enviar mensagem: {exc}", "error")
        st.error(f"Erro ao enviar mensagem: {exc}")
    except Exception as exc:
        show_toast(f"Erro ao enviar mensagem: {exc}", "error")
        st.error(f"Erro ao enviar mensagem: {exc}")


def _handle_stream_response(
    api_client: ApiClient,
    payload: dict,
    loading_overlay: "st.delta_generator.DeltaGenerator" | None = None,
) -> None:  # type: ignore[name-defined]
    """Consume SSE stream and render tokens progressively with Streamlit-compatible fallback."""
    token_gen, metadata = api_client.stream_chat_message(payload)

    with st.chat_message("assistant"):
        streamed_text = render_token_stream(token_gen)
        if metadata:
            st.caption(
                f"⏱️ Processado em {float(metadata.get('processing_time_ms', 0)):.0f}ms | "
                f"Confiança: {float(metadata.get('confidence', 0)):.2%}"
            )
            _render_llm_status(metadata.get("llm_provider"), metadata.get("llm_fallback_reason"))
            render_sources_panel(metadata.get("sources", []))

    full_text = (streamed_text or "").strip()
    if not is_strict_chat_response(full_text):
        show_toast("A resposta foi descartada porque não seguiu o formato validado de evidência.", "error")
        st.session_state.conversation_id = metadata.get("conversation_id")
        return

    response_text = sanitize_chat_response(full_text)
    _notify_response_status(response_text)
    st.session_state.conversation_id = metadata.get("conversation_id")

    sources = metadata.get("sources", [])
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": response_text,
            "sources": sources,
            "processing_time_ms": metadata.get("processing_time_ms", 0),
            "confidence": metadata.get("confidence", 0),
            "llm_provider": metadata.get("llm_provider"),
            "llm_fallback_reason": metadata.get("llm_fallback_reason"),
        }
    )


def _validate_and_render_response(data: dict[str, Any]) -> None:
    raw_response_text = (data.get("response") or "").strip()
    if not is_strict_chat_response(raw_response_text):
        show_toast("A resposta foi descartada porque não seguiu o formato validado de evidência.", "error")
        st.session_state.conversation_id = data.get("conversation_id")
        return

    response_text = sanitize_chat_response(raw_response_text)
    _notify_response_status(response_text)
    st.session_state.conversation_id = data.get("conversation_id")

    sources = data.get("sources", [])
    with st.chat_message("assistant"):
        render_assistant_message(
            response_text,
            sources,
            data.get("processing_time_ms", 0),
            data.get("confidence", 0),
            data.get("llm_provider"),
            data.get("llm_fallback_reason"),
        )

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": response_text,
            "sources": sources,
            "processing_time_ms": data.get("processing_time_ms", 0),
            "confidence": data.get("confidence", 0),
            "llm_provider": data.get("llm_provider"),
            "llm_fallback_reason": data.get("llm_fallback_reason"),
        }
    )


def _notify_response_status(response_text: str) -> None:
    normalized_text = response_text.lower()
    if "evidência insuficiente" in normalized_text or "não encontrei evidência suficiente" in normalized_text:
        show_toast("Sem evidência suficiente nos documentos indexados", "warning")
    elif "gerador de linguagem não está disponível" in normalized_text:
        show_toast("Contexto encontrado, mas o gerador de resposta está indisponível", "warning")
    else:
        show_toast("Resposta gerada com sucesso", "success")


def _render_llm_status(llm_provider: str | None, llm_fallback_reason: str | None) -> None:
    if llm_provider == "ollama":
        if llm_fallback_reason:
            st.info(f"Provider ativo: Ollama (fallback automatico). Motivo: {llm_fallback_reason}")
        else:
            st.info("Provider ativo: Ollama")
    elif llm_provider == "openai":
        st.caption("Provider ativo: OpenAI")
