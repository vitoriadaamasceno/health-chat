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
from frontend_app.ui.theme import render_loading_overlay, show_toast


def render_chat_interface(api_client: ApiClient) -> None:
    """Render the complete chat interaction flow."""
    st.subheader("💬 Chat com Assistente de Saúde")
    available_llm_options = detect_available_llm_options()
    has_external_llm = len(available_llm_options) > 1

    st.session_state.messages = sanitize_message_history(st.session_state.messages)

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                render_assistant_message(
                    message["content"],
                    message.get("sources", []),
                    message.get("processing_time_ms", 0.0),
                    message.get("confidence", 0.0),
                )
            else:
                st.write(message["content"])

    _, controls_column = st.columns([0.9, 0.1])
    with controls_column:
        use_ollama = _render_llm_selector(available_llm_options, has_external_llm)

    user_input = st.chat_input("Digite sua pergunta sobre saúde...")
    if not user_input:
        return

    st.session_state.messages.append({"role": "user", "content": user_input})
    show_toast("Mensagem enviada. Processando resposta...", "info")

    with st.chat_message("user"):
        st.write(user_input)

    _handle_chat_response(api_client, user_input, use_ollama)


def _render_llm_selector(options: list[tuple[str, str]], has_external_llm: bool) -> bool:
    if has_external_llm:
        llm_labels = [label for label, _ in options]
        default_index = next((index for index, (_, value) in enumerate(options) if value == "ollama"), 0)
        selected_llm_label = st.radio(
            "LLM",
            llm_labels,
            index=default_index,
            horizontal=False,
            help="Escolha o modelo de linguagem",
        )
        return dict(options)[selected_llm_label] == "ollama"

    st.caption("🦙 Ollama selecionado automaticamente")
    return True


def _handle_chat_response(api_client: ApiClient, user_input: str, use_ollama: bool) -> None:
    loading_overlay = st.empty()
    use_stream = st.session_state.get("use_stream", True)
    try:
        payload = {
            "message": user_input,
            "conversation_id": st.session_state.conversation_id,
            "use_ollama": use_ollama,
        }
        if use_stream:
            _handle_stream_response(api_client, payload, loading_overlay)
        else:
            with st.spinner("🔍 Buscando informações..."):
                render_loading_overlay(
                    loading_overlay,
                    "Buscando evidências, validando a resposta e montando a saída final.",
                )
                data = api_client.send_chat_message(payload)
                _validate_and_render_response(data)
    except FrontendApiError as exc:
        show_toast(f"Erro ao enviar mensagem: {exc}", "error")
        st.error(f"Erro ao enviar mensagem: {exc}")
    except Exception as exc:
        show_toast(f"Erro ao enviar mensagem: {exc}", "error")
        st.error(f"Erro ao enviar mensagem: {exc}")
    finally:
        loading_overlay.empty()


def _handle_stream_response(api_client: ApiClient, payload: dict, loading_overlay: "st.delta_generator.DeltaGenerator") -> None:  # type: ignore[name-defined]
    """Consume SSE stream and render tokens progressively with Streamlit-compatible fallback."""
    render_loading_overlay(
        loading_overlay,
        "Transmitindo tokens da resposta e consolidando metadados finais.",
    )
    token_gen, metadata = api_client.stream_chat_message(payload)

    with st.chat_message("assistant"):
        streamed_text = render_token_stream(token_gen)
        if metadata:
            st.caption(
                f"⏱️ Processado em {float(metadata.get('processing_time_ms', 0)):.0f}ms | "
                f"Confiança: {float(metadata.get('confidence', 0)):.2%}"
            )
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
        )

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": response_text,
            "sources": sources,
            "processing_time_ms": data.get("processing_time_ms", 0),
            "confidence": data.get("confidence", 0),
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
