"""Streamlit-version-safe token stream renderer.

Streamlit 1.28.x does not expose ``st.write_stream``. This module
provides a single function that:

* uses ``st.write_stream`` when available;
* falls back to incremental rendering via ``st.empty().markdown(...)``.

Extracted from ``frontend_app.features.chat`` to keep the chat feature
focused on orchestration (Single Responsibility) and to make the stream
rendering trivially testable in isolation.
"""
from __future__ import annotations

import importlib
from typing import Any, Iterable


def render_token_stream(token_gen: Iterable[Any]) -> str:
    """Render an iterable of token chunks and return the joined text.

    Streamlit is imported lazily so test suites can swap
    ``sys.modules["streamlit"]`` for a stub before each call.
    """
    st = importlib.import_module("streamlit")

    write_stream = getattr(st, "write_stream", None)
    if callable(write_stream):
        streamed_text = write_stream(token_gen)
        return str(streamed_text or "")

    buffer: list[str] = []
    placeholder = st.empty()
    for token in token_gen:
        if token is None:
            continue
        buffer.append(str(token))
        placeholder.markdown("".join(buffer))
    return "".join(buffer)
