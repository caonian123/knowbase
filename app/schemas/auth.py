from pydantic import BaseModel
from typing import Optional, List


class LoginRequest(BaseModel):
    """登录请求"""
    username: str
    password: str
    captchaId: str
    captcha: str


class UserInfo(BaseModel):
    """用户信息（保持前端 camelCase 兼容）"""
    id: str
    username: str
    email: str
    avatar: Optional[str] = None
    role: str = "user"
    permissions: List[str] = []
    orgId: Optional[int] = None
    createdAt: Optional[str] = None
    lastLoginAt: Optional[str] = None

    class Config:
        from_attributes = True
        populate_by_name = True


class TokenResponse(BaseModel):
    """Token 响应"""
    token: str
    refreshToken: str
    expiresIn: int
    user: UserInfo


class RefreshTokenRequest(BaseModel):
    """刷新 Token 请求"""
    refreshToken: str
