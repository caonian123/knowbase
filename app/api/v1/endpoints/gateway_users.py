"""网关管理接口 - 用户管理（含角色分配）"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_password_hash
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.user_role import UserRole
from app.models.role import Role
from app.services.rbac_service import RBACService
from app.schemas.gateway import (
    UserManageCreate, UserManageUpdate, UserManageResponse,
    UserRoleAssign, RoleResponse,
)
from app.schemas.response import success

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


@router.get("/manage/users", response_model=List[UserManageResponse])
async def list_users(
    skip: int = 0,
    limit: int = 100,
    is_active: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取用户列表"""
    query = select(User)
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    query = query.where(User.is_deleted == False).offset(skip).limit(limit).order_by(User.created_at.desc())
    result = await db.execute(query)
    users = list(result.scalars().all())

    response = []
    for user in users:
        # 查询用户角色
        rbac = RBACService(db)
        roles = await rbac.get_roles_by_user(user.id)
        response.append(UserManageResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            avatar=user.avatar,
            role=user.role,
            permissions=user.permissions or [],
            is_active=user.is_active,
            org_id=getattr(user, 'org_id', None),
            created_at=user.created_at,
            last_login_at=user.last_login_at,
            roles=[RoleResponse.model_validate(r) for r in roles],
        ))
    return response


@router.get("/manage/users/{user_id}", response_model=UserManageResponse)
async def get_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取用户详情"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.is_deleted:
        raise HTTPException(status_code=404, detail="用户不存在")

    rbac = RBACService(db)
    roles = await rbac.get_roles_by_user(user.id)

    return UserManageResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        avatar=user.avatar,
        role=user.role,
        permissions=user.permissions or [],
        is_active=user.is_active,
        org_id=getattr(user, 'org_id', None),
        created_at=user.created_at,
        last_login_at=user.last_login_at,
        roles=[RoleResponse.model_validate(r) for r in roles],
    )


@router.post("/manage/users", response_model=UserManageResponse)
async def create_user(
    data: UserManageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建用户"""
    # 检查用户名唯一性
    existing = await db.execute(select(User).where(User.username == data.username))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="用户名已存在")

    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="邮箱已存在")

    import uuid
    user = User(
        id=str(uuid.uuid4()),
        username=data.username,
        email=data.email,
        password=get_password_hash(data.password),
        role=data.role,
        permissions=data.permissions or [],
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # 分配角色
    if data.role == "admin":
        admin_role = await db.execute(select(Role).where(Role.name == "admin"))
        role_obj = admin_role.scalar_one_or_none()
        if role_obj:
            rbac = RBACService(db)
            await rbac.assign_role(user.id, role_obj.id)

    return UserManageResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        avatar=user.avatar,
        role=user.role,
        permissions=user.permissions or [],
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
        roles=[],
    )


@router.put("/manage/users/{user_id}", response_model=UserManageResponse)
async def update_user(
    user_id: str,
    data: UserManageUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新用户"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.is_deleted:
        raise HTTPException(status_code=404, detail="用户不存在")

    update_data = data.model_dump(exclude_unset=True)
    if "password" in update_data and update_data["password"]:
        update_data["password"] = get_password_hash(update_data["password"])

    for key, value in update_data.items():
        if value is not None and hasattr(user, key):
            setattr(user, key, value)
    await db.commit()
    await db.refresh(user)

    rbac = RBACService(db)
    roles = await rbac.get_roles_by_user(user.id)

    return UserManageResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        avatar=user.avatar,
        role=user.role,
        permissions=user.permissions or [],
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
        roles=[RoleResponse.model_validate(r) for r in roles],
    )


@router.delete("/manage/users/{user_id}")
async def delete_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除用户（软删除）"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.is_deleted:
        raise HTTPException(status_code=404, detail="用户不存在")

    user.is_deleted = True
    user.is_active = False
    await db.commit()
    return success(message="用户已删除")


@router.post("/manage/users/{user_id}/roles")
async def assign_user_roles(
    user_id: str,
    data: UserRoleAssign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """为用户分配角色"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.is_deleted:
        raise HTTPException(status_code=404, detail="用户不存在")

    rbac = RBACService(db)
    # 先清除现有角色
    await db.execute(
        UserRole.__table__.delete().where(UserRole.user_id == user_id)
    )
    await db.commit()

    # 分配新角色
    for role_id in data.role_ids:
        await rbac.assign_role(user_id, role_id)

    return success(message="角色分配成功")


@router.get("/manage/users/{user_id}/permissions")
async def get_user_permissions(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取用户权限列表"""
    rbac = RBACService(db)
    permissions = await rbac.get_user_permissions(user_id)
    return {"permissions": list(permissions)}
