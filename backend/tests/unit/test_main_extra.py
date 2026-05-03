"""Cobertura de app.main: ciclo de vida (lifespan failure) e root endpoint."""
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


def test_lifespan_init_failure(monkeypatch):
    from app import main as main_module

    monkeypatch.setattr(
        main_module,
        "init_db",
        MagicMock(side_effect=RuntimeError("nope")),
    )
    with pytest.raises(RuntimeError):
        with TestClient(main_module.app):
            pass


def test_main_run_block(monkeypatch):
    """Cobre o bloco __main__ chamando o módulo via runpy."""
    import sys
    import types

    fake_uv = types.ModuleType("uvicorn")
    fake_uv.run = MagicMock()
    monkeypatch.setitem(sys.modules, "uvicorn", fake_uv)
    # Avoid runpy RuntimeWarning when module was imported earlier in this session.
    sys.modules.pop("app.main", None)

    import runpy

    runpy.run_module("app.main", run_name="__main__")
    fake_uv.run.assert_called()
