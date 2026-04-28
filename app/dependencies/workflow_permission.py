from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user
from app.models.user import User
from app.models.biz_role import biz_role_workflow, biz_user_role
from app.models.api_workflow import ApiWorkflow


async def check_workflow_permission(
    flow_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ApiWorkflow:
    """
    校验当前业务用户是否有权限使用指定智能体应用。
    超级用户跳过权限检查。
    """
    # 查询智能体
    result = await db.execute(
        select(ApiWorkflow).where(ApiWorkflow.flow_id == flow_id, ApiWorkflow.is_active == True)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail=f"Workflow '{flow_id}' not found or disabled")

    # 管理员直接放行
    if current_user.role == "admin":
        return workflow

    # 查询用户是否通过角色关联了该智能体
    stmt = (
        select(biz_role_workflow.c.workflow_id)
        .join(biz_user_role, biz_user_role.c.role_id == biz_role_workflow.c.role_id)
        .where(
            biz_user_role.c.user_id == current_user.id,
            biz_role_workflow.c.workflow_id == workflow.id,
        )
    )
    result = await db.execute(stmt)
    if not result.first():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to use this workflow"
        )

    return workflow
