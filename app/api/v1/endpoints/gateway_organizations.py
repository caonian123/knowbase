"""网关管理接口 - 组织机构管理"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.services.organization_service import OrganizationService
from app.schemas.gateway import OrganizationCreate, OrganizationUpdate
from app.schemas.response import success

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


@router.get("/organizations/tree")
async def get_organization_tree(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取组织机构树"""
    svc = OrganizationService(db)
    tree = await svc.get_tree()
    return success(data=tree)


@router.get("/organizations")
async def list_organizations(
    is_active: bool = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取组织机构列表"""
    svc = OrganizationService(db)
    orgs = await svc.list_all(is_active=is_active)
    return success(data=orgs)


@router.get("/organizations/{org_id}")
async def get_organization(
    org_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取组织机构详情"""
    svc = OrganizationService(db)
    org = await svc.get_by_id(org_id)
    if not org:
        raise HTTPException(status_code=404, detail="组织机构不存在")
    return success(data=org)


@router.post("/organizations")
async def create_organization(
    data: OrganizationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建组织机构"""
    svc = OrganizationService(db)
    existing = await svc.get_by_code(data.code)
    if existing:
        raise HTTPException(status_code=400, detail="组织编码已存在")

    if data.parent_id is not None:
        parent = await svc.get_by_id(data.parent_id)
        if not parent:
            raise HTTPException(status_code=400, detail="上级组织不存在")

    org = await svc.create(
        name=data.name,
        code=data.code,
        parent_id=data.parent_id,
        description=data.description,
        leader=data.leader,
        sort_order=data.sort_order,
    )
    return success(data=org)


@router.put("/organizations/{org_id}")
async def update_organization(
    org_id: int,
    data: OrganizationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新组织机构"""
    svc = OrganizationService(db)
    if data.code is not None:
        existing = await svc.get_by_code(data.code)
        if existing and existing.id != org_id:
            raise HTTPException(status_code=400, detail="组织编码已存在")

    if data.parent_id is not None:
        if data.parent_id == org_id:
            raise HTTPException(status_code=400, detail="不能将自己设为上级组织")
        parent = await svc.get_by_id(data.parent_id)
        if not parent:
            raise HTTPException(status_code=400, detail="上级组织不存在")
        descendant_ids = await svc.get_descendant_ids(org_id)
        if data.parent_id in descendant_ids:
            raise HTTPException(status_code=400, detail="不能将子组织设为上级组织，会形成循环引用")

    org = await svc.update(org_id, **data.model_dump(exclude_unset=True))
    if not org:
        raise HTTPException(status_code=404, detail="组织机构不存在")
    return success(data=org)


@router.delete("/organizations/{org_id}")
async def delete_organization(
    org_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除组织机构"""
    svc = OrganizationService(db)
    deleted = await svc.delete(org_id)
    if not deleted:
        raise HTTPException(status_code=400, detail="组织机构不存在或存在子组织，无法删除")
    return success(message="组织机构已删除")
