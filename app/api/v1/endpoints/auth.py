from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.repositories.captcha_repository import CaptchaRepository
from app.services.auth_service import AuthService
from app.schemas.auth import LoginRequest, RefreshTokenRequest, TokenResponse
from app.dependencies.auth import get_current_active_user

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """用户登录，获取token"""
    user_repo = UserRepository(db)
    captcha_repo = CaptchaRepository(db)
    auth_service = AuthService(user_repo, captcha_repo)
    token_response = await auth_service.login(request)
    return token_response


@router.post("/refresh")
async def refresh_token(request: RefreshTokenRequest):
    """刷新token"""
    data = await AuthService.refresh_token(request.refreshToken)
    return data


@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_active_user),
):
    """登出"""
    # TODO: 从请求中获取 refreshToken 并使其失效
    await AuthService.logout()
    return None
