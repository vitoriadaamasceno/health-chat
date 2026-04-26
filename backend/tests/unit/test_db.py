"""Cobertura de app.db.get_db, init_db, drop_all_tables, get_engine."""
from unittest.mock import MagicMock, patch

import pytest

from app import db as db_module


def test_get_engine_returns_engine():
    assert db_module.get_engine() is db_module.engine


def test_get_db_yields_then_closes():
    gen = db_module.get_db()
    session = next(gen)
    assert session is not None
    try:
        next(gen)
    except StopIteration:
        pass


def test_get_db_handles_exception(monkeypatch):
    bad_session = MagicMock()
    bad_session.close = MagicMock()
    bad_session.rollback = MagicMock()

    monkeypatch.setattr(db_module, "SessionLocal", lambda: bad_session)
    gen = db_module.get_db()
    next(gen)
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("x"))
    bad_session.rollback.assert_called()
    bad_session.close.assert_called()


def test_init_db_success(monkeypatch):
    fake_meta = MagicMock()
    fake_meta.create_all = MagicMock()
    monkeypatch.setattr(db_module.Base, "metadata", fake_meta)
    db_module.init_db()
    fake_meta.create_all.assert_called()


def test_init_db_failure(monkeypatch):
    fake_meta = MagicMock()
    fake_meta.create_all = MagicMock(side_effect=RuntimeError("x"))
    monkeypatch.setattr(db_module.Base, "metadata", fake_meta)
    with pytest.raises(RuntimeError):
        db_module.init_db()


def test_drop_all_tables(monkeypatch):
    fake_meta = MagicMock()
    fake_meta.drop_all = MagicMock()
    monkeypatch.setattr(db_module.Base, "metadata", fake_meta)
    db_module.drop_all_tables()
    fake_meta.drop_all.assert_called()
