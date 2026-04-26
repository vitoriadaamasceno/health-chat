"""Frontend configuration and constants."""
from __future__ import annotations

import os
import re
from collections import OrderedDict

import streamlit as st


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


def configure_page() -> None:
    """Apply Streamlit page configuration."""
    st.set_page_config(
        page_title="Chatbot Vigilância em Saúde",
        page_icon="🏥",
        layout="wide",
        initial_sidebar_state="expanded",
    )


def detect_available_llm_options() -> list[tuple[str, str]]:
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
