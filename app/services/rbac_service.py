from typing import List, Optional, Set
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete as sa_delete

from app.core.redis_client import get_redis
from app.models.role import Role
from app.models.permission import Permission
from app.models.user_role import UserRole
from app.models.role_permission import RolePermission


class RBACService:
    """RBAC权限服务"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_permissions(self, user_id: str) -> Set[str]:
        redis = await get_redis()
        cache_key = f"auth:user_permissions:{user_id}"

        try:
            cached = await redis.smembers(cache_key)
            if cached:
                return set(cached)
        except Exception:
            pass

        query = (
            select(Permission.name)
            .join(RolePermission, Permission.id == RolePermission.permission_id)
            .join(UserRole, RolePermission.role_id == UserRole.role_id)
            .where(UserRole.user_id == user_id)
        )
        result = await self.db.execute(query)
        permissions = {row[0] for row in result.all()}

        try:
            if permissions:
                await redis.sadd(cache_key, *permissions)
                await redis.expire(cache_key, 1800)  # 300s → 1800s (30分钟)，权限变更时主动清除
        except Exception:
            pass

        return permissions

    async def has_permission(self, user_id: str, required_permission: str) -> bool:
        permissions = await self.get_user_permissions(user_id)
        return required_permission in permissions

    async def has_any_permission(self, user_id: str, permissions: List[str]) -> bool:
        user_perms = await self.get_user_permissions(user_id)
        return bool(user_perms.intersection(set(permissions)))

    async def assign_role(self, user_id: str, role_id: int) -> bool:
        existing = await self.db.execute(
            select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.role_id == role_id,
            )
        )
        if existing.scalar_one_or_none():
            return True

        user_role = UserRole(user_id=user_id, role_id=role_id)
        self.db.add(user_role)
        await self.db.flush()

        try:
            redis = await get_redis()
            await redis.delete(f"auth:user_permissions:{user_id}")
        except Exception:
            pass
        return True

    async def remove_role(self, user_id: str, role_id: int) -> bool:
        await self.db.execute(
            sa_delete(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.role_id == role_id,
            )
        )
        await self.db.flush()

        try:
            redis = await get_redis()
            await redis.delete(f"auth:user_permissions:{user_id}")
        except Exception:
            pass
        return True

    async def create_role(self, name: str, description: Optional[str] = None) -> Role:
        role = Role(name=name, description=description)
        self.db.add(role)
        await self.db.flush()
        await self.db.refresh(role)
        return role

    async def create_permission(self, name: str, description: Optional[str] = None) -> Permission:
        perm = Permission(name=name, description=description)
        self.db.add(perm)
        await self.db.flush()
        await self.db.refresh(perm)
        return perm

    async def assign_permission_to_role(self, role_id: int, permission_id: int) -> bool:
        existing = await self.db.execute(
            select(RolePermission).where(
                RolePermission.role_id == role_id,
                RolePermission.permission_id == permission_id,
            )
        )
        if existing.scalar_one_or_none():
            return True

        rp = RolePermission(role_id=role_id, permission_id=permission_id)
        self.db.add(rp)
        await self.db.flush()
        return True

    async def get_roles_by_user(self, user_id: str) -> List[Role]:
        query = (
            select(Role)
            .join(UserRole, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())
