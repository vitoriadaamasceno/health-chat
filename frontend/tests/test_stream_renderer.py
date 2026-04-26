"""Unit tests for ``frontend_app.ui.stream_renderer``."""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

FRONTEND_ROOT = Path(__file__).resolve().parents[1]
if str(FRONTEND_ROOT) not in sys.path:
    sys.path.insert(0, str(FRONTEND_ROOT))


class _FakePlaceholder:
    def __init__(self) -> None:
        self.last_value: str | None = None

    def markdown(self, value: str) -> None:
        self.last_value = value

    def empty(self) -> None:
        self.last_value = None


def _install_fake_streamlit(monkeypatch: pytest.MonkeyPatch, *, with_write_stream: bool):
    placeholder = _FakePlaceholder()
    fake_st = types.ModuleType("streamlit")
    fake_st.empty = lambda: placeholder  # type: ignore[attr-defined]

    if with_write_stream:
        def _write_stream(token_gen):  # type: ignore[no-untyped-def]
            return "".join(str(token) for token in token_gen)

        fake_st.write_stream = _write_stream  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "streamlit", fake_st)
    return fake_st, placeholder


def _import_stream_renderer():
    # Force fresh import so it binds to the fake streamlit currently installed.
    sys.modules.pop("frontend_app.ui.stream_renderer", None)
    from frontend_app.ui import stream_renderer  # type: ignore[import-not-found]

    return stream_renderer


def test_render_token_stream_uses_native_write_stream_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_fake_streamlit(monkeypatch, with_write_stream=True)
    renderer = _import_stream_renderer()
    assert renderer.render_token_stream(iter(["Olá ", "mundo"])) == "Olá mundo"


def test_render_token_stream_falls_back_when_write_stream_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, placeholder = _install_fake_streamlit(monkeypatch, with_write_stream=False)
    renderer = _import_stream_renderer()
    assert renderer.render_token_stream(iter(["a ", "b ", "c"])) == "a b c"
    assert placeholder.last_value == "a b c"


def test_render_token_stream_ignores_none_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_streamlit(monkeypatch, with_write_stream=False)
    renderer = _import_stream_renderer()
    assert renderer.render_token_stream(iter(["a", None, "b"])) == "ab"
