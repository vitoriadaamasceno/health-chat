"""
FastAPI dependencies for shared resources
"""
from functools import lru_cache
from typing import Generator, Optional

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db as _get_db
from app.models.database import User


def get_db() -> Generator[Session, None, None]:
    """
    Get database session.

    FastAPI automatically handles sync generators in async context.
    This is the correct pattern for SQLAlchemy sessions.

    Usage: db: Session = Depends(get_db)
    """
    yield from _get_db()


async def get_current_user(
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(default=None),
) -> User:
    """
    Get current authenticated user
    In production, extract user_id from JWT token
    Usage: user: User = Depends(get_current_user)
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization.replace("Bearer ", "").strip()
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )

    return user


async def get_optional_current_user(
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(default=None),
) -> Optional[User]:
    """Resolve authenticated user when a bearer token is present.

    Keeps backward compatibility for environments where auth is not fully enabled.
    """
    if not authorization:
        return None
    try:
        token = authorization.replace("Bearer ", "").strip()
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
        user_id = payload.get("sub")
        if not user_id:
            return None
        return (
            db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
        )
    except Exception:
        return None


async def verify_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Verify user is admin
    Usage: user: User = Depends(verify_admin)
    """
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


@lru_cache(maxsize=1)
def _build_rag_service():
    """Construct a single RAGService for the process lifetime.

    Imported lazily to avoid initializing the embedding/vector clients at
    module import time (e.g. during Alembic runs or tests that don't need RAG).
    """
    from app.services.embeddings import build_embedding_provider
    from app.services.rag_service import RAGService

    return RAGService(embedding_provider=build_embedding_provider())


def get_rag_service():
    """FastAPI dependency that returns the shared RAGService singleton."""
    return _build_rag_service()
