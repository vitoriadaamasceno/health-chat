"""Cobertura de app.seed_data."""
from unittest.mock import MagicMock


def test_seed_creates_users(monkeypatch):
    from app import seed_data

    fake_session = MagicMock()
    # First two queries: admin_user None, demo_user None
    fake_session.query.return_value.filter.return_value.first.side_effect = [
        None,
        None,
    ]
    fake_session.query.return_value.all.return_value = [
        MagicMock(
            email="admin@chatbot.local",
            full_name="Admin",
            is_admin=True,
            is_active=True,
        ),
    ]

    monkeypatch.setattr(seed_data, "SessionLocal", lambda: fake_session)
    monkeypatch.setattr(seed_data, "init_db", lambda: None)
    monkeypatch.setattr(seed_data.pwd_context, "hash", lambda p: "h")
    seed_data.seed_database()
    assert fake_session.add.call_count == 2
    fake_session.close.assert_called()


def test_seed_skips_existing(monkeypatch):
    from app import seed_data

    existing = MagicMock()
    fake_session = MagicMock()
    fake_session.query.return_value.filter.return_value.first.side_effect = [
        existing,
        existing,
    ]
    fake_session.query.return_value.all.return_value = []
    monkeypatch.setattr(seed_data, "SessionLocal", lambda: fake_session)
    monkeypatch.setattr(seed_data, "init_db", lambda: None)
    seed_data.seed_database()
    assert fake_session.add.call_count == 0


def test_seed_failure(monkeypatch):
    from app import seed_data

    fake_session = MagicMock()
    fake_session.query.side_effect = RuntimeError("boom")
    monkeypatch.setattr(seed_data, "SessionLocal", lambda: fake_session)
    monkeypatch.setattr(seed_data, "init_db", lambda: None)
    import pytest

    with pytest.raises(RuntimeError):
        seed_data.seed_database()
    fake_session.rollback.assert_called()
    fake_session.close.assert_called()


def test_seed_main_block(monkeypatch):
    import sys

    sys.modules.pop("app.seed_data", None)
    import runpy

    runpy.run_module("app.seed_data", run_name="__main__")
