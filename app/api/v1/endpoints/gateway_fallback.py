"""网关管理接口 - 降级配置管理"""
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.fallback_config import FallbackConfig
from app.schemas.gateway import (
    FallbackConfigCreate, FallbackConfigUpdate, FallbackConfigResponse,
)
from app.schemas.response import success
from app.core.redis_client import get_redis
from app.services.config_watcher import ConfigWatcher
from app.services.fallback_service import FallbackService

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


# ==================== 降级配置 ====================

@router.get("/fallback/configs", response_model=List[FallbackConfigResponse])
async def list_fallback_configs(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取降级配置列表"""
    result = await db.execute(
        select(FallbackConfig).offset(skip).limit(limit).order_by(FallbackConfig.id.desc())
    )
    return list(result.scalars().all())


@router.post("/fallback/configs", response_model=FallbackConfigResponse)
async def create_fallback_config(
    data: FallbackConfigCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建降级配置"""
    existing = await db.execute(
        select(FallbackConfig).where(FallbackConfig.endpoint == data.endpoint)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="该接口的降级配置已存在")

    config = FallbackConfig(**data.model_dump())
    db.add(config)
    await db.commit()
    await db.refresh(config)

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("fallback", data.endpoint, "update")

    return config


@router.put("/fallback/configs/{config_id}", response_model=FallbackConfigResponse)
async def update_fallback_config(
    config_id: int,
    data: FallbackConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新降级配置"""
    result = await db.execute(select(FallbackConfig).where(FallbackConfig.id == config_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="降级配置不存在")

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(config, key, value)
    await db.commit()
    await db.refresh(config)

    # 清除Redis缓存
    redis = await get_redis()
    await redis.delete(f"fallback:config:{config.endpoint}")

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("fallback", config.endpoint, "update")

    return config


@router.delete("/fallback/configs/{config_id}")
async def delete_fallback_config(
    config_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除降级配置"""
    result = await db.execute(select(FallbackConfig).where(FallbackConfig.id == config_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="降级配置不存在")

    endpoint = config.endpoint

    # 清除Redis缓存
    redis = await get_redis()
    await redis.delete(f"fallback:config:{endpoint}")

    await db.delete(config)
    await db.commit()

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("fallback", endpoint, "delete")

    return success(message="降级配置已删除")


# ==================== 降级缓冲队列管理 ====================

@router.get("/fallback/buffer/{endpoint}")
async def get_fallback_buffer(
    endpoint: str,
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_active_user),
):
    """获取异步缓冲队列中的请求"""
    requests = await FallbackService.get_buffered_requests(endpoint, limit)
    queue_size = await FallbackService.get_buffer_queue_size(endpoint)
    return {
        "endpoint": endpoint,
        "queue_size": queue_size,
        "items": requests,
    }
