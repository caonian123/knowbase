import uuid
from typing import Optional, List
from fastapi import HTTPException, status

from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate
from app.repositories.user_repository import UserRepository
from app.core.security import get_password_hash, verify_password


class UserService:
    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    async def get_user(self, user_id: str) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user

    async def get_users(self, skip: int = 0, limit: int = 100) -> List[User]:
        return await self.user_repo.get_all(skip, limit)

    async def create_user(self, user_in: UserCreate) -> User:
        # 检查邮箱是否已存在
        if await self.user_repo.get_by_email(user_in.email):
            raise HTTPException(status_code=400, detail="Email already registered")

        # 检查用户名是否已存在
        if await self.user_repo.get_by_username(user_in.username):
            raise HTTPException(status_code=400, detail="Username already taken")

        # 创建用户
        user = User(
            id=uuid.uuid4().hex[:16],
            email=user_in.email,
            username=user_in.username,
            password=get_password_hash(user_in.password),
            role="user",
            is_active=True,
            is_deleted=False,
        )
        return await self.user_repo.create(user)

    async def authenticate(self, username: str, password: str) -> Optional[User]:
        # 支持用户名或邮箱登录
        user = await self.user_repo.get_by_username(username)
        if not user:
            user = await self.user_repo.get_by_email(username)
        if not user:
            return None
        if not verify_password(password, user.password):
            return None
        return user
