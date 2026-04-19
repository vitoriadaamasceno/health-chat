"""
Streamlit frontend for Chatbot RAG application
"""
import streamlit as st
import requests
import json
import re
import html
from textwrap import dedent
from datetime import datetime
from typing import Optional
import os
from collections import OrderedDict

# Page configuration
st.set_page_config(
    page_title="Chatbot Vigilância em Saúde",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Configuration
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
API_BASE = f"{BACKEND_URL}/api"


TOAST_STYLES = {
    "success": {"icon": "✅", "prefix": "Sucesso"},
    "warning": {"icon": "⚠️", "prefix": "Atenção"},
    "error": {"icon": "❌", "prefix": "Erro"},
    "info": {"icon": "ℹ️", "prefix": "Info"},
}

STRICT_BULLET_PATTERN = re.compile(r'^-\s+.+\|\s*Evidência:\s*"[^"]+"\s*$')
INSUFFICIENT_RESPONSE = "Evidência insuficiente nos trechos recuperados para esta parte da pergunta."


LOADING_OVERLAY_CSS = """
<style>
.chat-loading-overlay {
    position: fixed;
    inset: 0;
    z-index: 9999;
    display: flex;
    align-items: center;
    justify-content: center;
    background:
        radial-gradient(circle at top, rgba(59, 130, 246, 0.20), transparent 34%),
        linear-gradient(180deg, rgba(2, 6, 23, 0.78), rgba(15, 23, 42, 0.92));
    backdrop-filter: blur(10px) saturate(1.1);
}

.chat-loading-card {
    min-width: min(92vw, 420px);
    padding: 1.35rem 1.5rem;
    border-radius: 20px;
    border: 1px solid rgba(148, 163, 184, 0.24);
    background:
        linear-gradient(180deg, rgba(15, 23, 42, 0.96), rgba(15, 23, 42, 0.86));
    color: #e2e8f0;
    box-shadow:
        0 30px 80px rgba(0, 0, 0, 0.54),
        inset 0 1px 0 rgba(255, 255, 255, 0.06);
}

.chat-loading-title {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    font-weight: 700;
    font-size: 1.02rem;
    margin: 0;
}

.chat-loading-subtitle {
    margin: 0.65rem 0 0;
    color: #cbd5e1;
    font-size: 0.92rem;
    line-height: 1.4;
}

.chat-loading-meta {
    margin-top: 0.9rem;
    display: flex;
    gap: 0.45rem;
    flex-wrap: wrap;
}

.chat-loading-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.36rem 0.65rem;
    border-radius: 999px;
    border: 1px solid rgba(96, 165, 250, 0.22);
    background: rgba(30, 41, 59, 0.78);
    color: #bfdbfe;
    font-size: 0.78rem;
    letter-spacing: 0.01em;
}

.chat-loading-dot {
    width: 0.8rem;
    height: 0.8rem;
    border-radius: 999px;
    background: linear-gradient(180deg, #93c5fd, #60a5fa);
    box-shadow: 0 0 0 0 rgba(96, 165, 250, 0.45);
    animation: chat-loading-pulse 1.1s ease-in-out infinite;
}

.chat-response-card {
    margin-top: 0.35rem;
    padding: 0.95rem 1rem;
    border-radius: 16px;
    border: 1px solid rgba(148, 163, 184, 0.16);
    background: rgba(15, 23, 42, 0.84);
    color: #e2e8f0;
}

.chat-response-card--warning {
    border-color: rgba(245, 158, 11, 0.32);
    background: rgba(69, 26, 3, 0.52);
}

.chat-response-card--error {
    border-color: rgba(248, 113, 113, 0.34);
    background: rgba(69, 10, 10, 0.54);
}

.chat-response-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    margin-bottom: 0.65rem;
}

.chat-response-title {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    font-weight: 700;
    font-size: 0.95rem;
}

.chat-response-badge {
    display: inline-flex;
    align-items: center;
    padding: 0.28rem 0.55rem;
    border-radius: 999px;
    font-size: 0.72rem;
    letter-spacing: 0.02em;
    border: 1px solid rgba(148, 163, 184, 0.18);
    background: rgba(30, 41, 59, 0.82);
    color: #cbd5e1;
}

.chat-response-badge--warning {
    color: #fde68a;
    border-color: rgba(245, 158, 11, 0.3);
}

.chat-response-badge--error {
    color: #fecaca;
    border-color: rgba(248, 113, 113, 0.3);
}

.chat-response-body {
    white-space: pre-wrap;
    line-height: 1.5;
}

.chat-section {
    margin-top: 0.75rem;
}

.chat-section-title {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.84rem;
    font-weight: 700;
    color: #cbd5e1;
    letter-spacing: 0.02em;
    text-transform: uppercase;
    margin-bottom: 0.35rem;
}

.chat-bullet-list {
    margin: 0;
    padding-left: 1rem;
}

.chat-bullet-item {
    margin: 0.28rem 0;
    line-height: 1.45;
}

.chat-evidence-inline {
    display: inline;
    color: #93c5fd;
}

.chat-response-caption {
    margin-top: 0.7rem;
    color: #94a3b8;
    font-size: 0.8rem;
}

.chat-response-sources {
    margin-top: 0.85rem;
}

.chat-source-card {
    margin: 0.55rem 0;
    padding: 0.72rem 0.8rem;
    border-radius: 12px;
    border: 1px solid rgba(148, 163, 184, 0.16);
    background: rgba(15, 23, 42, 0.72);
}

.chat-source-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.6rem;
    margin-bottom: 0.45rem;
}

.chat-source-title {
    color: #e2e8f0;
    font-weight: 650;
    font-size: 0.86rem;
}

.chat-source-confidence {
    color: #93c5fd;
    font-weight: 700;
    font-size: 0.78rem;
}

.chat-source-snippet {
    color: #cbd5e1;
    font-size: 0.83rem;
    line-height: 1.38;
}

@keyframes chat-loading-pulse {
    0% { transform: scale(0.85); opacity: 0.35; }
    50% { transform: scale(1.15); opacity: 1; }
    100% { transform: scale(0.85); opacity: 0.35; }
}
</style>
"""


APP_THEME_CSS = """
<style>
div[data-testid="stToast"] {
    border-radius: 16px !important;
    border: 1px solid rgba(148, 163, 184, 0.18) !important;
    background: rgba(15, 23, 42, 0.96) !important;
    color: #e2e8f0 !important;
    box-shadow: 0 18px 40px rgba(0, 0, 0, 0.32) !important;
    backdrop-filter: blur(10px) saturate(1.1) !important;
}

div[data-testid="stToast"] svg {
    color: currentColor !important;
}

div[data-testid="stToast"] [data-testid="stMarkdownContainer"] {
    color: #e2e8f0 !important;
    font-weight: 500;
}

div[data-testid="stToast"] [data-testid="stMarkdownContainer"] p {
    margin: 0 !important;
}
</style>
"""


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


def show_toast(message: str, level: str = "info"):
    """Show standardized toast notification."""
    style = TOAST_STYLES.get(level, TOAST_STYLES["info"])
    st.toast(f"{style['prefix']}: {message}", icon=style["icon"])


def detect_available_llm_options():
    """Detect configured LLM providers from environment variables."""
    providers = OrderedDict()

    if os.getenv("OPENAI_API_KEY"):
        providers["OpenAI GPT-4o"] = "openai"
    if os.getenv("AZURE_OPENAI_API_KEY"):
        providers["Azure OpenAI"] = "azure_openai"
    if os.getenv("ANTHROPIC_API_KEY"):
        providers["Anthropic Claude"] = "anthropic"
    if os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"):
        providers["Google Gemini"] = "gemini"
    if os.getenv("GROQ_API_KEY"):
        providers["Groq"] = "groq"

    providers["Ollama Local"] = "ollama"
    return list(providers.items())


def init_session_state():
    """Initialize session state variables"""
    if "conversation_id" not in st.session_state:
        st.session_state.conversation_id = None
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "uploaded_documents" not in st.session_state:
        st.session_state.uploaded_documents = []


def sanitize_message_history(messages):
    """Normalize stored assistant messages to the strict display format."""
    sanitized_messages = []
    for message in messages:
        if message.get("role") == "assistant":
            sanitized_message = dict(message)
            sanitized_message["content"] = sanitize_chat_response(message.get("content", ""))
            sanitized_messages.append(sanitized_message)
        else:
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


def parse_strict_bullets(response_text: str):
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


def render_sources_panel(sources):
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


def render_assistant_message(response_text: str, sources, processing_time_ms: float = 0.0, confidence: float = 0.0):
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
    st.markdown(
        dedent(
            f"""
            <div class="{card_class}">
                <div class="chat-response-header">
                    <div class="chat-response-title">{icon}<span>{title_text}</span></div>
                    <span class="{badge_class}">{badge_text}</span>
                </div>
                <div class="chat-response-body">{safe_response}</div>
                <div class="chat-response-caption">⏱️ Processado em {processing_time_ms:.0f}ms | Confiança: {confidence:.2%}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    if sources:
        render_sources_panel(sources)


def render_loading_overlay(target, message: str = "Processando resposta..."):
    """Render a dark overlay while the chat request is pending."""
    target.markdown(
        LOADING_OVERLAY_CSS
        + dedent(
            f"""
            <div class="chat-loading-overlay">
                <div class="chat-loading-card" role="status" aria-live="polite">
                    <div class="chat-loading-title"><span class="chat-loading-dot"></span>Carregando resposta</div>
                    <p class="chat-loading-subtitle">{message}</p>
                    <div class="chat-loading-meta">
                        <span class="chat-loading-pill">Validando evidências</span>
                        <span class="chat-loading-pill">Aplicando formato estrito</span>
                    </div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def inject_app_theme():
    """Inject global theme styles once per render."""
    st.markdown(APP_THEME_CSS, unsafe_allow_html=True)


def display_disclaimer():
    """Display health disclaimer"""
    st.warning(
        """
        ⚠️ **DISCLAIMER IMPORTANTE**
        
        Este chatbot é uma ferramenta de **apoio informativo** baseada em documentos de vigilância em saúde.
        
        **Ele NÃO substitui:**
        - Consulta com profissional de saúde qualificado
        - Diagnóstico clínico profissional
        - Atendimento médico emergencial
        
        Em caso de emergência, procure **imediatamente** um serviço de saúde.
        """
    )


def upload_document():
    """Handle document upload"""
    st.subheader("📄 Upload de Documentos")
    
    uploaded_file = st.file_uploader(
        "Selecione um arquivo PDF",
        type=["pdf"],
        accept_multiple_files=False
    )
    
    col1, col2 = st.columns(2)
    
    with col1:
        description = st.text_area(
            "Descrição (opcional)",
            max_chars=500
        )
    
    with col2:
        if uploaded_file is not None:
            if st.button("📤 Upload Documento", use_container_width=True):
                with st.spinner("Processando documento..."):
                    try:
                        files = {"file": (uploaded_file.name, uploaded_file, uploaded_file.type)}
                        params = {"description": description} if description else {}

                        response = requests.post(
                            f"{API_BASE}/documents/upload",
                            files=files,
                            params=params,
                            timeout=120,
                        )

                        response_data = response.json()

                        if response.ok:
                            stages = response_data.get("stages", [])
                            for stage in stages:
                                status = stage.get("status", "info")
                                message = stage.get("message", "Etapa concluída")
                                if status == "success":
                                    show_toast(message, "success")
                                elif status == "warning":
                                    show_toast(message, "warning")
                                elif status == "error":
                                    show_toast(message, "error")
                                else:
                                    show_toast(message, "info")

                            if response_data.get("indexed"):
                                show_toast("Upload concluído com sucesso", "success")
                                st.success("✅ Documento recebido, salvo e indexado com sucesso!")
                            else:
                                show_toast("Upload concluído com pendências", "warning")
                                st.warning("⚠️ Documento salvo, mas a indexação ficou pendente ou parcial.")

                            document_info = response_data.get("document")
                            if document_info:
                                st.session_state.uploaded_documents.insert(0, document_info)
                            st.rerun()
                        else:
                            detail = response_data.get("detail") or response_data.get("message") or "Erro desconhecido"
                            show_toast(f"Falha no upload: {detail}", "error")
                            st.error(f"Erro no upload: {detail}")
                    
                    except Exception as e:
                        show_toast(f"Erro na requisição: {str(e)}", "error")
                        st.error(f"Erro na requisição: {str(e)}")


def list_documents():
    """Display list of uploaded documents"""
    st.subheader("📚 Documentos Indexados")
    
    try:
        response = requests.get(f"{API_BASE}/documents", timeout=30)
        response.raise_for_status()
        documents = response.json()

        if st.session_state.uploaded_documents:
            existing_ids = {doc.get("id") for doc in documents if isinstance(doc, dict)}
            for cached_document in st.session_state.uploaded_documents:
                if cached_document.get("id") not in existing_ids:
                    documents.insert(0, cached_document)
        
        if documents:
            for doc in documents:
                with st.expander(f"📋 {doc.get('filename', 'Documentos sem nome')}"):
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.metric("Páginas", doc.get('pages', 'N/A'))
                    with col2:
                        st.metric("Tamanho", f"{doc.get('file_size', 0) / 1024:.1f} KB")
                    with col3:
                        st.metric("Data", doc.get('created_at', 'N/A'))
                    
                    if doc.get('description'):
                        st.write(f"**Descrição:** {doc['description']}")

                    st.caption(
                        f"Indexado: {'sim' if doc.get('is_indexed') else 'não'}"
                    )
                    
                    if st.button("🗑️ Deletar", key=f"delete_{doc['id']}"):
                        try:
                            delete_response = requests.delete(
                                f"{API_BASE}/documents/{doc['id']}",
                                timeout=30,
                            )
                            delete_data = delete_response.json()

                            if delete_response.ok:
                                show_toast("Documento deletado com sucesso", "success")
                                warning_message = delete_data.get("warning")
                                if warning_message:
                                    show_toast(warning_message, "warning")

                                st.session_state.uploaded_documents = [
                                    cached_doc
                                    for cached_doc in st.session_state.uploaded_documents
                                    if cached_doc.get("id") != doc.get("id")
                                ]
                                st.rerun()
                            else:
                                detail = delete_data.get("detail") or delete_data.get("message") or "Erro desconhecido"
                                show_toast(f"Erro ao deletar: {detail}", "error")
                                st.error(f"Erro ao deletar documento: {detail}")
                        except Exception as e:
                            show_toast(f"Erro ao deletar: {str(e)}", "error")
                            st.error(f"Erro ao deletar documento: {str(e)}")
        else:
            st.info("Nenhum documento indexado ainda. Faça upload de um documento para começar!")
    
    except Exception as e:
        show_toast(f"Erro ao listar documentos: {str(e)}", "error")
        st.error(f"Erro ao listar documentos: {str(e)}")


def chat_interface():
    """Main chat interface"""
    st.subheader("💬 Chat com Assistente de Saúde")
    available_llm_options = detect_available_llm_options()
    has_external_llm = len(available_llm_options) > 1

    st.session_state.messages = sanitize_message_history(st.session_state.messages)
    
    # Display chat history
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
    
    # Chat controls
    col1, col2 = st.columns([0.9, 0.1])

    with col2:
        if has_external_llm:
            llm_labels = [label for label, _ in available_llm_options]
            default_index = next((index for index, (_, value) in enumerate(available_llm_options) if value == "ollama"), 0)
            selected_llm_label = st.radio(
                "LLM",
                llm_labels,
                index=default_index,
                horizontal=False,
                help="Escolha o modelo de linguagem",
            )
            use_ollama = dict(available_llm_options)[selected_llm_label] == "ollama"
        else:
            use_ollama = True
            st.caption("🦙 Ollama selecionado automaticamente")

    user_input = st.chat_input("Digite sua pergunta sobre saúde...")
    
    if user_input:
        # Add user message to history
        st.session_state.messages.append({"role": "user", "content": user_input})
        show_toast("Mensagem enviada. Processando resposta...", "info")
        
        with st.chat_message("user"):
            st.write(user_input)
        
        # Get response from backend
        loading_overlay = st.empty()
        try:
            with st.spinner("🔍 Buscando informações..."):
                payload = {
                    "message": user_input,
                    "conversation_id": st.session_state.conversation_id,
                    "use_ollama": use_ollama
                }

                render_loading_overlay(loading_overlay, "Buscando evidências, validando a resposta e montando a saída final.")

                response = requests.post(f"{API_BASE}/chat", json=payload, timeout=120)
                response.raise_for_status()
                data = response.json()

                raw_response_text = (data.get("response") or "").strip()
                if not is_strict_chat_response(raw_response_text):
                    show_toast("A resposta foi descartada porque não seguiu o formato validado de evidência.", "error")
                    st.session_state.conversation_id = data.get("conversation_id")
                    return

                response_text = sanitize_chat_response(raw_response_text)
                normalized_text = response_text.lower()
                if "evidência insuficiente" in normalized_text or "não encontrei evidência suficiente" in normalized_text:
                    show_toast("Sem evidência suficiente nos documentos indexados", "warning")
                elif "gerador de linguagem não está disponível" in normalized_text:
                    show_toast("Contexto encontrado, mas o gerador de resposta está indisponível", "warning")
                else:
                    show_toast("Resposta gerada com sucesso", "success")
                
                # Update session state
                st.session_state.conversation_id = data.get("conversation_id")
                
                # Display assistant response
                try:
                    with st.chat_message("assistant"):
                        sources = data.get("sources", [])
                        render_assistant_message(
                            response_text,
                            sources,
                            data.get("processing_time_ms", 0),
                            data.get("confidence", 0),
                        )
                except Exception as render_error:
                    show_toast(f"Falha ao exibir a resposta: {str(render_error)}", "error")
                    return
                
                # Add to history
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": sanitize_chat_response(response_text),
                    "sources": sources
                    ,"processing_time_ms": data.get("processing_time_ms", 0),
                    "confidence": data.get("confidence", 0),
                })
        
        except Exception as e:
            show_toast(f"Erro ao enviar mensagem: {str(e)}", "error")
            st.error(f"Erro ao enviar mensagem: {str(e)}")
        finally:
            loading_overlay.empty()


def main():
    """Main app"""
    init_session_state()
    inject_app_theme()
    
    # Sidebar
    with st.sidebar:
        st.title("🏥 Chatbot Vigilância em Saúde")
        st.markdown("---")
        
        if st.button("🆕 Nova Conversa", use_container_width=True):
            st.session_state.conversation_id = None
            st.session_state.messages = []
            st.rerun()
        
        st.markdown("---")
        
        tabs = st.tabs(["📚 Documentos", "⚙️ Configurações"])
        
        with tabs[0]:
            with st.expander("📤 Upload", expanded=True):
                upload_document()
            
            st.markdown("---")
            list_documents()
        
        with tabs[1]:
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
            
            chunk_size = st.slider("Tamanho do Chunk", 200, 1000, 500, step=50)
            top_k = st.slider("Top K Resultados", 1, 10, 5)
            
            st.markdown("---")
            st.info(
                """
                **Sobre esta aplicação:**
                - Versão: 0.1.0
                - Stack: FastAPI + Streamlit + ChromaDB
                - LLM: OpenAI/Ollama
                """
            )
    
    # Main content
    display_disclaimer()
    chat_interface()


if __name__ == "__main__":
    main()
