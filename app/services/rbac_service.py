from typing import List, Optional, Set
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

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
        """获取用户的所有权限（含缓存）"""
        redis = await get_redis()
        cache_key = f"auth:user_permissions:{user_id}"

        # 尝试从缓存读取
        cached = await redis.smembers(cache_key)
        if cached:
            return set(cached)

        # 从数据库查询
        query = (
            select(Permission.name)
            .join(RolePermission, Permission.id == RolePermission.permission_id)
            .join(UserRole, RolePermission.role_id == UserRole.role_id)
            .where(UserRole.user_id == user_id)
        )
        result = await self.db.execute(query)
        permissions = {row[0] for row in result.all()}

        # 写入缓存
        if permissions:
            await redis.sadd(cache_key, *permissions)
            await redis.expire(cache_key, 300)

        return permissions

    async def has_permission(self, user_id: str, required_permission: str) -> bool:
        """检查用户是否拥有指定权限"""
        permissions = await self.get_user_permissions(user_id)
        return required_permission in permissions

    async def has_any_permission(self, user_id: str, permissions: List[str]) -> bool:
        """检查用户是否拥有任意一个权限"""
        user_perms = await self.get_user_permissions(user_id)
        return bool(user_perms.intersection(set(permissions)))

    async def assign_role(self, user_id: str, role_id: int) -> bool:
        """为用户分配角色"""
        from sqlalchemy.dialects.postgresql import insert

        stmt = insert(UserRole).values(user_id=user_id, role_id=role_id)
        stmt = stmt.on_conflict_do_nothing(index_elements=["user_id", "role_id"])
        await self.db.execute(stmt)
        await self.db.commit()

        # 清除缓存
        redis = await get_redis()
        await redis.delete(f"auth:user_permissions:{user_id}")
        return True

    async def remove_role(self, user_id: str, role_id: int) -> bool:
        """移除用户角色"""
        await self.db.execute(
            UserRole.__table__.delete().where(
                UserRole.user_id == user_id,
                UserRole.role_id == role_id
            )
        )
        await self.db.commit()

        redis = await get_redis()
        await redis.delete(f"auth:user_permissions:{user_id}")
        return True

    async def create_role(self, name: str, description: Optional[str] = None) -> Role:
        """创建角色"""
        role = Role(name=name, description=description)
        self.db.add(role)
        await self.db.commit()
        await self.db.refresh(role)
        return role

    async def create_permission(self, name: str, description: Optional[str] = None) -> Permission:
        """创建权限"""
        perm = Permission(name=name, description=description)
        self.db.add(perm)
        await self.db.commit()
        await self.db.refresh(perm)
        return perm

    async def assign_permission_to_role(self, role_id: int, permission_id: int) -> bool:
        """为角色分配权限"""
        from sqlalchemy.dialects.postgresql import insert

        stmt = insert(RolePermission).values(role_id=role_id, permission_id=permission_id)
        stmt = stmt.on_conflict_do_nothing(index_elements=["role_id", "permission_id"])
        await self.db.execute(stmt)
        await self.db.commit()
        return True

    async def get_roles_by_user(self, user_id: str) -> List[Role]:
        """获取用户的所有角色"""
        query = (
            select(Role)
            .join(UserRole, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())
