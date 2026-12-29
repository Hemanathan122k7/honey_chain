"""
FastAPI dependency: resolve the current authenticated user from the JWT bearer token.
Enforces role isolation — beekeepers can only access their own resources.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=True)


async def _get_user_from_token(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    token = credentials.credentials
    try:
        payload = decode_token(token)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Wrong token type")

    user_id = int(payload["sub"])
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

    return user


CurrentUser = Annotated[User, Depends(_get_user_from_token)]


def require_role(*roles: UserRole):
    """Dependency factory that restricts access to specific roles."""
    async def checker(current_user: CurrentUser) -> User:
        if current_user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return current_user
    return checker


RequireAdmin = Depends(require_role(UserRole.ADMIN))
RequireBeekeeper = Depends(require_role(UserRole.BEEKEEPER, UserRole.ADMIN))


async def verify_hive_ownership(hive_id: int, current_user: User, db: AsyncSession) -> None:
    """
    Raise 403 if a beekeeper tries to access a hive they don't own.
    Admins pass unconditionally.
    """
    if current_user.role == UserRole.ADMIN:
        return
    from app.models.hive import Hive
    result = await db.execute(
        select(Hive).where(Hive.id == hive_id, Hive.owner_id == current_user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this hive")
