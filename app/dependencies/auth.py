from functools import wraps
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_access_token, is_token_blacklisted
from app.models.user import User
from app.repositories.user_repository import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # 检查 JWT 黑名单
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


def require_permission(permission: str):
    """权限装饰器工厂

    用法:
        @router.get("/gateway/...", dependencies=[Depends(require_permission("gateway:admin"))])

    或者直接在端点函数中:
        async def my_endpoint(user: User = Depends(require_permission("gateway:admin"))):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user)
    ) -> User:
        # admin 角色拥有所有权限
        if hasattr(current_user, 'role') and current_user.role == 'admin':
            return current_user

        # 检查用户权限列表
        user_permissions = getattr(current_user, 'permissions', []) or []

        # 支持通配符: gateway:admin 匹配 gateway:* 和 *:admin
        has_permission = False
        for p in user_permissions:
            if p == permission:
                has_permission = True
                break
            # 通配符匹配
            if p.endswith(':*'):
                prefix = p[:-1]  # gateway:
                if permission.startswith(prefix):
                    has_permission = True
                    break
            if p == '*':
                has_permission = True
                break

        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: requires '{permission}'",
            )

        return current_user

    return permission_checker
