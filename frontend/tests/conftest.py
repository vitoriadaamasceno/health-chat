"""conftest do frontend: stub de streamlit reutilizável."""
import sys
import types

import pytest


class _SessionState(dict):
    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __setattr__(self, key, value):
        self[key] = value


class _DeltaGen:
    def markdown(self, *a, **k):
        return None

    def empty(self):
        return None


class _Spinner:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Tab:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Container:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def write(self, *a, **k):
        return None

    def markdown(self, *a, **k):
        return None


class _Sidebar:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __getattr__(self, item):
        # qualquer atributo no sidebar vira no-op
        def noop(*a, **k):
            return None

        return noop


def _make_streamlit_stub():
    mod = types.ModuleType("streamlit")
    mod.session_state = _SessionState()

    def write_stream(token_gen):
        return "".join(str(t) for t in token_gen)

    mod.write_stream = write_stream
    mod.markdown = lambda *a, **k: None
    mod.write = lambda *a, **k: None
    mod.warning = lambda *a, **k: None
    mod.error = lambda *a, **k: None
    mod.success = lambda *a, **k: None
    mod.info = lambda *a, **k: None
    mod.toast = lambda *a, **k: None
    mod.set_page_config = lambda *a, **k: None
    mod.subheader = lambda *a, **k: None
    mod.title = lambda *a, **k: None
    mod.caption = lambda *a, **k: None
    mod.metric = lambda *a, **k: None
    mod.button = lambda *a, **k: False
    mod.text_input = lambda *a, **k: ""
    mod.text_area = lambda *a, **k: ""
    mod.file_uploader = lambda *a, **k: None
    mod.chat_input = lambda *a, **k: None
    mod.chat_message = lambda *a, **k: _Container()
    mod.spinner = lambda *a, **k: _Spinner()
    mod.expander = lambda *a, **k: _Container()
    mod.empty = lambda: _DeltaGen()
    mod.columns = lambda spec: tuple(_Container() for _ in (spec if isinstance(spec, (list, tuple)) else range(spec)))
    mod.tabs = lambda labels: tuple(_Container() for _ in labels)
    mod.form = lambda *a, **k: _Container()
    mod.form_submit_button = lambda *a, **k: bool(mod.button(*a, **k))
    mod.radio = lambda *a, **k: a[1][0] if len(a) > 1 and a[1] else None
    mod.toggle = lambda *a, **k: k.get("value", True)
    mod.slider = lambda *a, **k: a[1] if len(a) > 1 else 0
    mod.rerun = lambda: None
    mod.sidebar = _Sidebar()

    delta = types.ModuleType("streamlit.delta_generator")
    delta.DeltaGenerator = _DeltaGen
    mod.delta_generator = delta

    return mod


@pytest.fixture(autouse=True)
def streamlit_stub(monkeypatch):
    stub = _make_streamlit_stub()
    monkeypatch.setitem(sys.modules, "streamlit", stub)
    monkeypatch.setitem(sys.modules, "streamlit.delta_generator", stub.delta_generator)
    yield stub


@pytest.fixture
def reset_modules():
    """Limpa imports do frontend_app entre testes."""
    keys = [k for k in list(sys.modules) if k.startswith("frontend_app")]
    for k in keys:
        del sys.modules[k]
    yield
    keys = [k for k in list(sys.modules) if k.startswith("frontend_app")]
    for k in keys:
        del sys.modules[k]
