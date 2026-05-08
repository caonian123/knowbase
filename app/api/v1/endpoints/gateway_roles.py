"""网关管理接口 - 角色管理"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission
from app.services.rbac_service import RBACService
from app.schemas.gateway import (
    RoleCreate, RoleUpdate, RoleResponse, RoleWithPermissions,
    PermissionCreate, PermissionUpdate, PermissionResponse,
    RolePermissionAssign,
)
from app.schemas.response import success, error

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


# ==================== 角色管理 ====================

@router.get("/roles", response_model=List[RoleResponse])
async def list_roles(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取角色列表"""
    from sqlalchemy import select
    result = await db.execute(
        select(Role).offset(skip).limit(limit).order_by(Role.id)
    )
    roles = list(result.scalars().all())
    return roles


@router.get("/roles/{role_id}", response_model=RoleWithPermissions)
async def get_role(
    role_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取角色详情（含权限列表）"""
    from sqlalchemy import select
    from app.models.role_permission import RolePermission
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="角色不存在")

    # 查询权限
    perm_result = await db.execute(
        select(Permission)
        .join(RolePermission, Permission.id == RolePermission.permission_id)
        .where(RolePermission.role_id == role_id)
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


@router.post("/roles", response_model=RoleResponse)
async def create_role(
    data: RoleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建角色"""
    rbac = RBACService(db)
    role = await rbac.create_role(name=data.name, description=data.description)
    return role


@router.put("/roles/{role_id}", response_model=RoleResponse)
async def update_role(
    role_id: int,
    data: RoleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新角色"""
    from sqlalchemy import select
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="角色不存在")

    if data.name is not None:
        role.name = data.name
    if data.description is not None:
        role.description = data.description
    await db.commit()
    await db.refresh(role)
    return role


@router.delete("/roles/{role_id}")
async def delete_role(
    role_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除角色"""
    from sqlalchemy import select
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="角色不存在")

    await db.delete(role)
    await db.commit()
    return success(message="角色已删除")


@router.post("/roles/{role_id}/permissions")
async def assign_permissions_to_role(
    role_id: int,
    data: RolePermissionAssign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """为角色分配权限"""
    rbac = RBACService(db)
    for perm_id in data.permission_ids:
        await rbac.assign_permission_to_role(role_id, perm_id)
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
    from sqlalchemy import select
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
    from sqlalchemy import select
    result = await db.execute(select(Permission).where(Permission.id == permission_id))
    perm = result.scalar_one_or_none()
    if not perm:
        raise HTTPException(status_code=404, detail="权限不存在")

    if data.name is not None:
        perm.name = data.name
    if data.description is not None:
        perm.description = data.description
    await db.commit()
    await db.refresh(perm)
    return perm


@router.delete("/permissions/{permission_id}")
async def delete_permission(
    permission_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除权限"""
    from sqlalchemy import select
    result = await db.execute(select(Permission).where(Permission.id == permission_id))
    perm = result.scalar_one_or_none()
    if not perm:
        raise HTTPException(status_code=404, detail="权限不存在")

    await db.delete(perm)
    await db.commit()
    return success(message="权限已删除")
