"""Session state management for the Streamlit frontend."""
from __future__ import annotations

import streamlit as st


def initialize_session_state() -> None:
    """Ensure all application state keys exist."""
    defaults = {
        "conversation_id": None,
        "messages": [],
        "uploaded_documents": [],
        "use_stream": True,
        "chat_submitting": False,
        "chat_draft_message": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset_conversation() -> None:
    """Clear the current chat context."""
    st.session_state.conversation_id = None
    st.session_state.messages = []
