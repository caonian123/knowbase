from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.user import UserResponse
from app.services.user_service import UserService
from app.repositories.user_repository import UserRepository
from app.dependencies.auth import get_current_active_user
from app.models.user import User

router = APIRouter()


@router.get("/users/me", response_model=UserResponse)
async def read_users_me(
    current_user: User = Depends(get_current_active_user)
):
    """获取当前用户信息"""
    return current_user


@router.get("/users/", response_model=List[UserResponse])
async def read_users(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """获取用户列表"""
    user_repo = UserRepository(db)
    user_service = UserService(user_repo)
    return await user_service.get_users(skip, limit)


@router.get("/users/{user_id}", response_model=UserResponse)
async def read_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """获取指定用户信息"""
    user_repo = UserRepository(db)
    user_service = UserService(user_repo)
    return await user_service.get_user(user_id)
