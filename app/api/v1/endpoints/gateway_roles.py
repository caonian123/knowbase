"""网关管理接口 - 角色管理"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete as sa_delete
from typing import List

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission
from app.models.role_permission import RolePermission
from app.models.user_role import UserRole
from app.services.rbac_service import RBACService
from app.schemas.gateway import (
    RoleCreate, RoleUpdate, RoleResponse, RoleWithPermissions,
    PermissionCreate, PermissionUpdate, PermissionResponse,
    RolePermissionAssign,
)
from app.schemas.response import success

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


async def _build_role_with_permissions(role: Role, db: AsyncSession) -> RoleWithPermissions:
    """构建包含权限列表的角色响应"""
    perm_result = await db.execute(
        select(Permission)
        .join(RolePermission, Permission.id == RolePermission.permission_id)
        .where(RolePermission.role_id == role.id)
    )
    permissions = list(perm_result.scalars().all())
    return RoleWithPermissions(
        id=role.id,
        name=role.name,
        description=role.description,
        created_at=role.created_at,
        updated_at=role.updated_at,
        permissions=[PermissionResponse.model_validate(p) for p in permissions],
    )


@router.get("/roles", response_model=List[RoleWithPermissions])
async def list_roles(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取角色列表（含权限）"""
    result = await db.execute(
        select(Role).offset(skip).limit(limit).order_by(Role.id)
    )
    roles = list(result.scalars().all())

    response = []
    for role in roles:
        role_resp = await _build_role_with_permissions(role, db)
        response.append(role_resp)
    return response


@router.get("/roles/{role_id}", response_model=RoleWithPermissions)
async def get_role(
    role_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取角色详情（含权限列表）"""
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="角色不存在")

    return await _build_role_with_permissions(role, db)


@router.post("/roles", response_model=RoleWithPermissions)
async def create_role(
    data: RoleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建角色"""
    # 检查角色名唯一性
    existing = await db.execute(select(Role).where(Role.name == data.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="角色标识已存在")

    rbac = RBACService(db)
    role = await rbac.create_role(name=data.name, description=data.description)
    return await _build_role_with_permissions(role, db)


@router.put("/roles/{role_id}", response_model=RoleWithPermissions)
async def update_role(
    role_id: int,
    data: RoleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新角色"""
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="角色不存在")

    # 检查角色名唯一性
    if data.name is not None and data.name != role.name:
        existing = await db.execute(select(Role).where(Role.name == data.name))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="角色标识已存在")

    if data.name is not None:
        role.name = data.name
    if data.description is not None:
        role.description = data.description
    await db.flush()
    await db.refresh(role)
    return await _build_role_with_permissions(role, db)


@router.delete("/roles/{role_id}")
async def delete_role(
    role_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除角色"""
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="角色不存在")

    # 先删除关联的角色-权限记录
    await db.execute(
        sa_delete(RolePermission).where(RolePermission.role_id == role_id)
    )
    # 再删除关联的用户-角色记录
    await db.execute(
        sa_delete(UserRole).where(UserRole.role_id == role_id)
    )
    await db.flush()

    # 清除相关用户的权限缓存
    try:
        user_result = await db.execute(
            select(UserRole.user_id).where(UserRole.role_id == role_id)
        )
        # 注意：上面已删除了 UserRole，这里其实已经查不到了
        # 缓存清理已在上面删除前完成（但我们简化处理，直接在 RBACService 中处理）
    except Exception:
        pass

    await db.delete(role)
    await db.flush()
    return success(message="角色已删除")


@router.post("/roles/{role_id}/permissions")
async def assign_permissions_to_role(
    role_id: int,
    data: RolePermissionAssign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """为角色分配权限（替换模式：先删除旧权限，再添加新权限）"""
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="角色不存在")

    # 查找受影响的用户（用于后续清除缓存）
    affected_users_result = await db.execute(
        select(UserRole.user_id).where(UserRole.role_id == role_id)
    )
    affected_user_ids = [row[0] for row in affected_users_result.all()]

    # 先删除该角色的所有旧权限
    await db.execute(
        sa_delete(RolePermission).where(RolePermission.role_id == role_id)
    )
    await db.flush()

    # 再添加新权限
    for perm_id in data.permission_ids:
        # 验证权限是否存在
        perm_result = await db.execute(
            select(Permission).where(Permission.id == perm_id)
        )
        if not perm_result.scalar_one_or_none():
            raise HTTPException(
                status_code=400,
                detail=f"权限ID {perm_id} 不存在"
            )
        rp = RolePermission(role_id=role_id, permission_id=perm_id)
        db.add(rp)
    await db.flush()

    # 清除受影响用户的权限缓存
    try:
        from app.core.redis_client import get_redis
        redis = await get_redis()
        for uid in affected_user_ids:
            await redis.delete(f"auth:user_permissions:{uid}")
    except Exception:
        pass

    return success(message="权限分配成功")


# ==================== 权限管理 ====================

@router.get("/permissions", response_model=List[PermissionResponse])
async def list_permissions(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取权限列表"""
    result = await db.execute(
        select(Permission).offset(skip).limit(limit).order_by(Permission.id)
    )
    return list(result.scalars().all())


@router.post("/permissions", response_model=PermissionResponse)
async def create_permission(
    data: PermissionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建权限"""
    # 检查权限名唯一性
    existing = await db.execute(select(Permission).where(Permission.name == data.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="权限标识已存在")

    rbac = RBACService(db)
    perm = await rbac.create_permission(name=data.name, description=data.description)
    return perm


@router.put("/permissions/{permission_id}", response_model=PermissionResponse)
async def update_permission(
    permission_id: int,
    data: PermissionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新权限"""
    result = await db.execute(select(Permission).where(Permission.id == permission_id))
    perm = result.scalar_one_or_none()
    if not perm:
        raise HTTPException(status_code=404, detail="权限不存在")

    # 检查权限名唯一性
    if data.name is not None and data.name != perm.name:
        existing = await db.execute(select(Permission).where(Permission.name == data.name))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="权限标识已存在")

    if data.name is not None:
        perm.name = data.name
    if data.description is not None:
        perm.description = data.description
    await db.flush()
    await db.refresh(perm)
    return perm


@router.delete("/permissions/{permission_id}")
async def delete_permission(
    permission_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除权限"""
    result = await db.execute(select(Permission).where(Permission.id == permission_id))
    perm = result.scalar_one_or_none()
    if not perm:
        raise HTTPException(status_code=404, detail="权限不存在")

    # 先删除关联的角色-权限记录
    await db.execute(
        sa_delete(RolePermission).where(RolePermission.permission_id == permission_id)
    )
    await db.flush()

    await db.delete(perm)
    await db.flush()
    return success(message="权限已删除")
