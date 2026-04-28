"""
[已废弃] 旧版认证工具模块

此模块已被以下新架构替代：
- app/core/security.py   — JWT 令牌创建/解码、密码哈希/验证
- app/dependencies/auth.py — 认证依赖（get_current_user, get_current_active_user）
- app/services/auth_service.py — 认证业务逻辑
- app/schemas/auth.py     — 认证相关 Pydantic 模型

请勿在新代码中引用此模块。
"""

from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import settings

security = HTTPBearer()

# 内存存储 refresh token（已迁移至 AuthService.REFRESH_TOKENS）
REFRESH_TOKENS: dict = {}


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """[已废弃] 请使用 app.core.security.create_access_token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """[已废弃] 请使用 app.core.security.create_refresh_token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def verify_token(token: str) -> Optional[dict]:
    """[已废弃] 请使用 app.core.security.decode_access_token"""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("sub") is None:
            return None
        return payload
    except JWTError:
        return None


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """[已废弃] 请使用 app.dependencies.auth.get_current_user"""
    token = credentials.credentials
    payload = verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证凭证",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def authenticate_user(username: str, password: str):
    """[已废弃] 请使用 app.services.auth_service.AuthService.authenticate"""
    # 原实现引用了不存在的 app.utils.crud 模块，已移除
    raise NotImplementedError("请使用 AuthService.authenticate() 替代")


# 兼容旧代码的常量引用
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
