"""Application composition root for the Streamlit frontend."""
from __future__ import annotations

import streamlit as st

from frontend_app.config import configure_page, detect_available_llm_options
from frontend_app.features.chat import render_chat_interface
from frontend_app.features.documents import render_document_list, render_document_upload
from frontend_app.services.api_client import ApiClient
from frontend_app.state import initialize_session_state, reset_conversation
from frontend_app.ui.theme import display_disclaimer, inject_app_theme


def main() -> None:
    """Bootstrap the Streamlit application."""
    configure_page()
    initialize_session_state()
    inject_app_theme()

    api_client = ApiClient()
    _render_sidebar(api_client)
    display_disclaimer()
    render_chat_interface(api_client)


def _render_sidebar(api_client: ApiClient) -> None:
    with st.sidebar:
        st.title("🏥 Chatbot Vigilância em Saúde")
        st.markdown("---")

        if st.button("🆕 Nova Conversa", use_container_width=True):
            reset_conversation()
            st.rerun()

        st.markdown("---")
        tabs = st.tabs(["📚 Documentos", "⚙️ Configurações"])

        with tabs[0]:
            with st.expander("📤 Upload", expanded=True):
                render_document_upload(api_client)
            st.markdown("---")
            render_document_list(api_client)

        with tabs[1]:
            _render_settings_tab()


def _render_settings_tab() -> None:
    st.subheader("Configurações")
    available_llm_options = detect_available_llm_options()
    if len(available_llm_options) > 1:
        model_choice = st.radio(
            "Modelo LLM",
            [label for label, _ in available_llm_options],
            index=next((index for index, (_, value) in enumerate(available_llm_options) if value == "ollama"), 0),
            help="Escolha o modelo de linguagem",
        )
        st.caption(f"Modelo selecionado: {model_choice}")
    else:
        st.info("Nenhuma LLM externa detectada. Ollama está sendo usado automaticamente.")

    st.markdown("---")
    st.session_state.use_stream = st.toggle(
        "⚡ Resposta em streaming (SSE)",
        value=st.session_state.get("use_stream", True),
        help="Exibe os tokens da resposta progressivamente via Server-Sent Events.",
    )

    st.slider("Tamanho do Chunk", 200, 1000, 500, step=50)
    st.slider("Top K Resultados", 1, 10, 5)
    st.markdown("---")
    st.info(
        """
        **Sobre esta aplicação:**
        - Versão: 0.1.0
        - Stack: FastAPI + Streamlit + ChromaDB
        - LLM: OpenAI/Ollama
        """
    )
