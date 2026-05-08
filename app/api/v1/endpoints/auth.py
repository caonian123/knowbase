from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Optional

from app.core.database import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.repositories.captcha_repository import CaptchaRepository
from app.services.auth_service import AuthService
from app.schemas.auth import LoginRequest, RefreshTokenRequest, TokenResponse
from app.dependencies.auth import get_current_active_user

router = APIRouter()


class LogoutRequest(BaseModel):
    refreshToken: Optional[str] = None


@router.post("/auth/login", response_model=TokenResponse)
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """用户登录，获取token"""
    user_repo = UserRepository(db)
    captcha_repo = CaptchaRepository(db)
    auth_service = AuthService(user_repo, captcha_repo)
    token_response = await auth_service.login(request)
    return token_response


@router.post("/auth/refresh")
async def refresh_token(request: RefreshTokenRequest):
    """刷新token"""
    data = await AuthService.refresh_token(request.refreshToken)
    return data


@router.post("/auth/logout")
async def logout(
    request: Request,
    body: LogoutRequest = None,
    current_user: User = Depends(get_current_active_user),
):
    """登出：将 access_token 加入黑名单 + 删除 refresh_token"""
    # 从 Authorization header 提取 access_token
    access_token = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        access_token = auth_header[7:]

    refresh_token_str = body.refreshToken if body else None

    await AuthService.logout(access_token=access_token, refresh_token_str=refresh_token_str)
    return {"message": "Logged out successfully"}
