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
    st.session_state.llm_runtime_status = api_client.get_runtime_llm_status()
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
            _render_settings_tab(api_client)


def _render_settings_tab(api_client: ApiClient) -> None:
    st.subheader("Configurações")
    available_llm_options = detect_available_llm_options()
    provider_labels = [label for label, _ in available_llm_options]
    runtime_status = st.session_state.get("llm_runtime_status")
    if not isinstance(runtime_status, dict):
        runtime_status = api_client.get_runtime_llm_status()
        st.session_state.llm_runtime_status = runtime_status

    openai_valid = bool(runtime_status.get("openai_valid"))
    health_unavailable = bool(runtime_status.get("health_unavailable"))

    if health_unavailable:
        st.warning("Nao foi possivel validar a OpenAI no backend. Ollama sera usado automaticamente.")
    elif openai_valid:
        st.success("OpenAI validada no healthcheck: provider primario para geracao de respostas.")
        st.caption("Fallback automatico ativo: em caso de erro na OpenAI, a aplicacao usa Ollama.")
    else:
        st.info("OpenAI indisponivel ou invalida no healthcheck. Ollama esta sendo usado automaticamente.")

    st.markdown("### Diagnostico LLM")
    st.markdown(
        "\n".join(
            [
                f"- **Provider primario:** {'OpenAI' if openai_valid else 'Ollama'}",
                "- **Fallback automatico:** Ollama",
                f"- **Providers detectados no ambiente:** {', '.join(provider_labels)}",
            ]
        )
    )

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
