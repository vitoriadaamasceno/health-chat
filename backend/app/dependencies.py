"""
FastAPI dependencies for shared resources
"""
from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional, Generator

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
    user_id: Optional[str] = None,  # This would come from JWT token in production
) -> User:
    """
    Get current authenticated user
    In production, extract user_id from JWT token
    Usage: user: User = Depends(get_current_user)
    """
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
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
