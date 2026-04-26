"""Cobertura de app.dependencies."""
from unittest.mock import MagicMock

import jwt
import pytest
from fastapi import HTTPException

from app import dependencies as deps
from app.config import settings
from app.models.database import User


@pytest.mark.asyncio
async def test_get_current_user_no_auth():
    with pytest.raises(HTTPException) as exc:
        await deps.get_current_user(db=MagicMock(), authorization=None)
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_invalid_token():
    with pytest.raises(HTTPException):
        await deps.get_current_user(db=MagicMock(), authorization="Bearer bad")


@pytest.mark.asyncio
async def test_get_current_user_missing_sub():
    token = jwt.encode({}, settings.secret_key, algorithm=settings.algorithm)
    with pytest.raises(HTTPException):
        await deps.get_current_user(db=MagicMock(), authorization=f"Bearer {token}")


@pytest.mark.asyncio
async def test_get_current_user_not_found(db_session):
    token = jwt.encode(
        {"sub": "missing"}, settings.secret_key, algorithm=settings.algorithm
    )
    with pytest.raises(HTTPException) as exc:
        await deps.get_current_user(db=db_session, authorization=f"Bearer {token}")
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_get_current_user_inactive(db_session):
    u = User(email="x@x.com", hashed_password="h", is_active=False)
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    token = jwt.encode({"sub": u.id}, settings.secret_key, algorithm=settings.algorithm)
    with pytest.raises(HTTPException) as exc:
        await deps.get_current_user(db=db_session, authorization=f"Bearer {token}")
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_get_current_user_success(db_session):
    u = User(email="y@y.com", hashed_password="h", is_active=True)
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    token = jwt.encode({"sub": u.id}, settings.secret_key, algorithm=settings.algorithm)
    out = await deps.get_current_user(db=db_session, authorization=f"Bearer {token}")
    assert out.id == u.id


@pytest.mark.asyncio
async def test_optional_no_auth():
    assert (
        await deps.get_optional_current_user(db=MagicMock(), authorization=None) is None
    )


@pytest.mark.asyncio
async def test_optional_invalid_token():
    assert (
        await deps.get_optional_current_user(db=MagicMock(), authorization="Bearer x")
        is None
    )


@pytest.mark.asyncio
async def test_optional_missing_sub(db_session):
    token = jwt.encode({}, settings.secret_key, algorithm=settings.algorithm)
    out = await deps.get_optional_current_user(
        db=db_session, authorization=f"Bearer {token}"
    )
    assert out is None


@pytest.mark.asyncio
async def test_optional_success(db_session):
    u = User(email="z@z.com", hashed_password="h", is_active=True)
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    token = jwt.encode({"sub": u.id}, settings.secret_key, algorithm=settings.algorithm)
    out = await deps.get_optional_current_user(
        db=db_session, authorization=f"Bearer {token}"
    )
    assert out and out.id == u.id


@pytest.mark.asyncio
async def test_verify_admin_ok():
    user = MagicMock(is_admin=True)
    out = await deps.verify_admin(current_user=user)
    assert out is user


@pytest.mark.asyncio
async def test_verify_admin_denied():
    user = MagicMock(is_admin=False)
    with pytest.raises(HTTPException):
        await deps.verify_admin(current_user=user)


def test_get_db_yields_session():
    gen = deps.get_db()
    s = next(gen)
    assert s is not None
    try:
        next(gen)
    except StopIteration:
        pass


def test_get_rag_service_caches(monkeypatch):
    deps._build_rag_service.cache_clear()
    fake = MagicMock()
    monkeypatch.setattr(
        "app.services.rag_service.RAGService",
        MagicMock(return_value=fake),
    )
    monkeypatch.setattr(
        "app.services.embeddings.build_embedding_provider",
        MagicMock(return_value=MagicMock()),
    )
    out1 = deps.get_rag_service()
    out2 = deps.get_rag_service()
    assert out1 is out2
