from functools import wraps
from typing import Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_access_token, is_token_blacklisted
from app.models.user import User
from app.repositories.user_repository import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_current_user(
    request: Request,
    token: Optional[str] = Depends(oauth2_scheme_optional),
    db: AsyncSession = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    auth_type = getattr(request.state, "auth_type", None)

    if auth_type == "api_key":
        user_id = getattr(request.state, "user_id", None)
        if not user_id:
            raise credentials_exception
        user_repo = UserRepository(db)
        user = await user_repo.get_by_id(str(user_id))
        if user is None:
            raise credentials_exception
        return user

    if not token:
        raise credentials_exception

    if await is_token_blacklisted(token):
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id: str = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if user is None:
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    if not current_user.is_active or current_user.is_deleted:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


def _match_permission(user_permissions: list, permission: str) -> bool:
    for p in user_permissions:
        if p == permission:
            return True
        if p.endswith(':*'):
            prefix = p[:-1]
            if permission.startswith(prefix):
                return True
        if p == '*':
            return True
    return False


def require_permission(permission: str):
    """权限装饰器工厂

    用法:
        @router.get("/gateway/...", dependencies=[Depends(require_permission("gateway:admin"))])

        或者直接在端点函数中:
        async def my_endpoint(user: User = Depends(require_permission("gateway:admin"))):
            ...
    """
    async def permission_checker(
        request: Request,
        current_user: User = Depends(get_current_active_user)
    ) -> User:
        if hasattr(current_user, 'role') and current_user.role == 'admin':
            return current_user

        user_permissions = getattr(current_user, 'permissions', []) or []

        auth_type = getattr(request.state, "auth_type", None)
        if auth_type == "api_key":
            api_key_permissions = getattr(request.state, "permissions", []) or []
            user_permissions = list(set(user_permissions) | set(api_key_permissions))

        if not _match_permission(user_permissions, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: requires '{permission}'",
            )

        return current_user

    return permission_checker
