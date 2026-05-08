from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user
from app.dependencies.workflow_permission import check_workflow_permission
from app.models.user import User
from app.models.api_workflow import ApiWorkflow
from app.models.biz_role import biz_role_workflow, biz_user_role
from app.repositories.api_workflow_repository import ApiWorkflowRepository
from app.schemas.api_workflow import ApiWorkflowCreate, ApiWorkflowUpdate, ApiWorkflowResponse
from app.services.api_workflow_service import ApiWorkflowService

router = APIRouter()


@router.get("/workflow/", response_model=List[ApiWorkflowResponse])
async def list_workflows(
    skip: int = 0, limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    """获取所有智能体配置"""
    svc = ApiWorkflowService(ApiWorkflowRepository(db))
    return await svc.get_all(skip, limit)


# ==================== 权限相关接口（放在 /{flow_id} 之前） ====================

@router.get("/workflow/my-workflows", response_model=List[ApiWorkflowResponse])
async def list_my_workflows(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    获取当前登录用户有权限使用的智能体列表。
    逻辑：当前用户 → 所属业务角色 → 关联的智能体。
    超级用户返回所有启用的智能体。
    """
    from sqlalchemy import exists

    if current_user.role == "admin":
        result = await db.execute(
            select(ApiWorkflow).where(ApiWorkflow.is_active == True)
        )
        rows = result.scalars().all()
        return [ApiWorkflowResponse.model_validate(r) for r in rows]

    # 使用子查询避免触发 ORM 关联加载，从而绕过 biz_user_role.user_id 类型不匹配问题
    subq = (
        select(biz_role_workflow.c.workflow_id)
        .join(biz_user_role, biz_user_role.c.role_id == biz_role_workflow.c.role_id)
        .where(biz_user_role.c.user_id == current_user.id)
        .scalar_subquery()
    )
    stmt = select(ApiWorkflow).where(
        ApiWorkflow.id.in_(subq),
        ApiWorkflow.is_active == True,
    )
    result = await db.execute(stmt)
    rows = result.scalars().all()
    return [ApiWorkflowResponse.model_validate(r) for r in rows]


@router.get("/workflow/access/{flow_id}", response_model=ApiWorkflowResponse)
async def access_workflow(
    workflow: ApiWorkflow = Depends(check_workflow_permission),
):
    """校验当前用户是否有权限使用指定智能体，通过返回配置，无权限返回 403"""
    return workflow


# ==================== CRUD ====================

@router.get("/workflow/{flow_id}", response_model=ApiWorkflowResponse)
async def get_workflow_by_flow_id(
    flow_id: str,
    db: AsyncSession = Depends(get_db),
):
    """根据 flow_id 获取智能体配置"""
    svc = ApiWorkflowService(ApiWorkflowRepository(db))
    return await svc.get_active_by_flow_id(flow_id)


@router.post("/workflow/", response_model=ApiWorkflowResponse, status_code=201)
async def create_workflow(
    data: ApiWorkflowCreate,
    db: AsyncSession = Depends(get_db),
):
    """新增智能体配置"""
    svc = ApiWorkflowService(ApiWorkflowRepository(db))
    return await svc.create(data)


@router.put("/workflow/{wf_id}", response_model=ApiWorkflowResponse)
async def update_workflow(
    wf_id: int,
    data: ApiWorkflowUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新智能体配置"""
    svc = ApiWorkflowService(ApiWorkflowRepository(db))
    return await svc.update(wf_id, data)


@router.delete("/workflow/{wf_id}", status_code=204)
async def delete_workflow(
    wf_id: int,
    db: AsyncSession = Depends(get_db),
):
    """删除智能体配置"""
    svc = ApiWorkflowService(ApiWorkflowRepository(db))
    await svc.delete(wf_id)
