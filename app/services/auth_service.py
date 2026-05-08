from datetime import datetime
from typing import Optional

from fastapi import HTTPException, status

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.repositories.captcha_repository import CaptchaRepository
from app.services.captcha_service import CaptchaService
from app.core.security import (
    verify_password, create_access_token, create_refresh_token,
    decode_access_token, blacklist_token, store_refresh_token,
    verify_refresh_token, remove_refresh_token, rotate_refresh_token,
    is_token_blacklisted,
)
from app.core.config import settings
from app.schemas.auth import LoginRequest, TokenResponse, UserInfo


class AuthService:
    def __init__(self, user_repo: UserRepository, captcha_repo: Optional[CaptchaRepository] = None):
        self.user_repo = user_repo
        self.captcha_repo = captcha_repo

    async def authenticate(self, username: str, password: str) -> Optional[User]:
        """验证用户名密码，返回 User 对象或 None"""
        user = await self.user_repo.get_by_username(username)
        if not user:
            user = await self.user_repo.get_by_email(username)
        if not user:
            return None
        if not verify_password(password, user.password):
            return None
        return user

    async def verify_captcha(self, captcha_id: str, captcha_code: str) -> bool:
        """验证验证码"""
        if not self.captcha_repo:
            return True
        captcha_service = CaptchaService(self.captcha_repo)
        return await captcha_service.verify_captcha(captcha_id, captcha_code)

    @staticmethod
    def user_to_user_info(user: User) -> UserInfo:
        """将 User ORM 对象转为 UserInfo schema"""
        return UserInfo(
            id=user.id,
            username=user.username,
            email=user.email,
            avatar=user.avatar,
            role=user.role,
            permissions=user.permissions or [],
            orgId=getattr(user, 'org_id', None),
            createdAt=user.created_at.isoformat() if user.created_at else None,
            lastLoginAt=user.last_login_at.isoformat() if user.last_login_at else None,
        )

    async def login(self, request: LoginRequest) -> TokenResponse:
        """用户登录，返回 TokenResponse"""
        # 验证验证码
        if not await self.verify_captcha(request.captchaId, request.captcha):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="验证码错误或已过期",
            )

        # 验证用户
        user = await self.authenticate(request.username, request.password)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="账号或密码错误",
            )

        if not user.is_active or user.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="账号已被禁用",
            )

        # 更新最后登录时间
        user.last_login_at = datetime.now()
        await self.user_repo.update(user)

        # 生成 token
        access_token = create_access_token(data={"sub": user.id})
        refresh_token = create_refresh_token(data={"sub": user.id})

        # 存储 refresh token 到 Redis（替代内存字典）
        await store_refresh_token(refresh_token, user.id, user.username)

        user_info = self.user_to_user_info(user)

        return TokenResponse(
            token=access_token,
            refreshToken=refresh_token,
            expiresIn=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=user_info,
        )

    @staticmethod
    async def refresh_token(refresh_token_str: str) -> dict:
        """刷新 token"""
        # 解码验证
        payload = decode_access_token(refresh_token_str)
        if not payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh Token 无效或已过期",
            )

        # 检查 token 类型
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的 Refresh Token",
            )

        # 检查是否在 Redis 已签发列表中
        stored_data = await verify_refresh_token(refresh_token_str)
        if not stored_data:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh Token 无效或已过期",
            )

        user_id = payload.get("sub")

        # 生成新 token
        new_access_token = create_access_token(data={"sub": user_id})
        new_refresh_token = create_refresh_token(data={"sub": user_id})

        # 轮换 refresh token（删除旧的，存储新的）
        await rotate_refresh_token(
            refresh_token_str, new_refresh_token,
            user_id, stored_data.get("username", "")
        )

        return {
            "token": new_access_token,
            "refreshToken": new_refresh_token,
            "expiresIn": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    @staticmethod
    async def logout(access_token: Optional[str] = None, refresh_token_str: Optional[str] = None) -> None:
        """登出：将 access_token 加入黑名单 + 删除 refresh_token"""
        # 将 access_token 加入黑名单
        if access_token:
            await blacklist_token(access_token)

        # 删除 refresh token
        if refresh_token_str:
            await remove_refresh_token(refresh_token_str)
