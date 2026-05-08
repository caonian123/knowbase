"""网关管理接口 - 认证日志查询"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional, List
from datetime import datetime

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.auth_log import AuthLog
from app.schemas.gateway import AuthLogResponse
from app.schemas.response import success

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


@router.get("/auth-logs", response_model=dict)
async def list_auth_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    user_id: Optional[str] = None,
    auth_type: Optional[str] = None,
    status: Optional[str] = None,
    ip_address: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """查询认证日志（支持多维度筛选）"""
    query = select(AuthLog)
    count_query = select(func.count(AuthLog.id))

    conditions = []
    if user_id:
        conditions.append(AuthLog.user_id == user_id)
    if auth_type:
        conditions.append(AuthLog.auth_type == auth_type)
    if status:
        conditions.append(AuthLog.status == status)
    if ip_address:
        conditions.append(AuthLog.ip_address == ip_address)
    if start_date:
        try:
            start_dt = datetime.fromisoformat(start_date)
            conditions.append(AuthLog.created_at >= start_dt)
        except ValueError:
            pass
    if end_date:
        try:
            end_dt = datetime.fromisoformat(end_date)
            conditions.append(AuthLog.created_at <= end_dt)
        except ValueError:
            pass

    if conditions:
        query = query.where(and_(*conditions))
        count_query = count_query.where(and_(*conditions))

    # 获取总数
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # 获取数据
    query = query.offset(skip).limit(limit).order_by(AuthLog.id.desc())
    result = await db.execute(query)
    logs = list(result.scalars().all())

    return {
        "total": total,
        "items": [AuthLogResponse.model_validate(log) for log in logs],
        "skip": skip,
        "limit": limit,
    }
