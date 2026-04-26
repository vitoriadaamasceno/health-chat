"""Theme, global CSS and user feedback components."""
from __future__ import annotations

from textwrap import dedent

import streamlit as st

from frontend_app.config import TOAST_STYLES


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


def inject_app_theme() -> None:
    """Inject global theme styles once per render."""
    st.markdown(APP_THEME_CSS, unsafe_allow_html=True)


def show_toast(message: str, level: str = "info") -> None:
    """Show standardized toast notification."""
    style = TOAST_STYLES.get(level, TOAST_STYLES["info"])
    st.toast(f"{style['prefix']}: {message}", icon=style["icon"])


def render_loading_overlay(target, message: str = "Processando resposta...") -> None:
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


def display_disclaimer() -> None:
    """Display health disclaimer."""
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
