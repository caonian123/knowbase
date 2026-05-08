"""网关管理接口 - 限流/熔断/降级配置管理 + 运行时统计"""
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.rate_limit_config import RateLimitConfig
from app.models.circuit_breaker_config import CircuitBreakerConfig as CircuitBreakerConfigModel
from app.schemas.gateway import (
    RateLimitConfigCreate, RateLimitConfigUpdate, RateLimitConfigResponse,
    CircuitBreakerConfigCreate, CircuitBreakerConfigUpdate, CircuitBreakerConfigResponse,
)
from app.schemas.response import success
from app.core.redis_client import get_redis
from app.core.circuit_breaker import CircuitBreakerManager, CircuitBreakerConfig
from app.services.config_watcher import ConfigWatcher
from app.services.stats_service import RateLimitStatsService, CircuitBreakerEventService

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


# ==================== 限流配置 ====================

@router.get("/rate-limit/configs", response_model=List[RateLimitConfigResponse])
async def list_rate_limit_configs(
    config_type: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取限流配置列表"""
    query = select(RateLimitConfig)
    if config_type:
        query = query.where(RateLimitConfig.config_type == config_type)
    query = query.offset(skip).limit(limit).order_by(RateLimitConfig.id.desc())
    result = await db.execute(query)
    return list(result.scalars().all())


@router.post("/rate-limit/configs", response_model=RateLimitConfigResponse)
async def create_rate_limit_config(
    data: RateLimitConfigCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建限流配置"""
    existing = await db.execute(
        select(RateLimitConfig).where(RateLimitConfig.config_key == data.config_key)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="配置键已存在")

    config = RateLimitConfig(**data.model_dump())
    db.add(config)
    await db.commit()
    await db.refresh(config)

    # 缓存到 Redis
    redis = await get_redis()
    cache_data = data.model_dump()
    await redis.setex(
        f"rate_limit:config:{data.config_key}",
        300,
        json.dumps(cache_data, default=str),
    )

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("rate_limit", data.config_key, "update")

    return config


@router.put("/rate-limit/configs/{config_id}", response_model=RateLimitConfigResponse)
async def update_rate_limit_config(
    config_id: int,
    data: RateLimitConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新限流配置"""
    result = await db.execute(select(RateLimitConfig).where(RateLimitConfig.id == config_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="限流配置不存在")

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(config, key, value)
    await db.commit()
    await db.refresh(config)

    # 更新 Redis 缓存
    redis = await get_redis()
    cache_data = {
        "config_key": config.config_key,
        "config_type": config.config_type,
        "qps_limit": config.qps_limit,
        "tps_limit": config.tps_limit,
        "concurrency_limit": config.concurrency_limit,
        "algorithm": config.algorithm,
        "burst": config.burst,
        "window_size": config.window_size,
        "enabled": config.enabled,
    }
    await redis.setex(
        f"rate_limit:config:{config.config_key}",
        300,
        json.dumps(cache_data, default=str),
    )

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("rate_limit", config.config_key, "update")

    return config


@router.delete("/rate-limit/configs/{config_id}")
async def delete_rate_limit_config(
    config_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除限流配置"""
    result = await db.execute(select(RateLimitConfig).where(RateLimitConfig.id == config_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="限流配置不存在")

    config_key = config.config_key

    # 清除 Redis 缓存
    redis = await get_redis()
    await redis.delete(f"rate_limit:config:{config_key}")

    await db.delete(config)
    await db.commit()

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("rate_limit", config_key, "delete")

    return success(message="限流配置已删除")


# ==================== 限流统计 ====================

@router.get("/rate-limit/stats")
async def get_rate_limit_stats(
    start_time: Optional[str] = Query(None, description="开始时间(ISO格式)"),
    end_time: Optional[str] = Query(None, description="结束时间(ISO格式)"),
    endpoint: Optional[str] = Query(None, description="接口路径"),
    current_user: User = Depends(get_current_active_user),
):
    """查询限流统计"""
    return await RateLimitStatsService.get_stats(
        start_time=start_time,
        end_time=end_time,
        endpoint=endpoint,
    )


# ==================== 熔断器配置 ====================

@router.get("/circuit-breaker/configs", response_model=List[CircuitBreakerConfigResponse])
async def list_circuit_breaker_configs(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取熔断器配置列表"""
    result = await db.execute(
        select(CircuitBreakerConfigModel).offset(skip).limit(limit).order_by(CircuitBreakerConfigModel.id.desc())
    )
    return list(result.scalars().all())


@router.post("/circuit-breaker/configs", response_model=CircuitBreakerConfigResponse)
async def create_circuit_breaker_config(
    data: CircuitBreakerConfigCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建熔断器配置"""
    existing = await db.execute(
        select(CircuitBreakerConfigModel).where(CircuitBreakerConfigModel.endpoint == data.endpoint)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="该接口的熔断器配置已存在")

    config = CircuitBreakerConfigModel(**data.model_dump())
    db.add(config)
    await db.commit()
    await db.refresh(config)

    # 缓存配置标记到Redis
    redis = await get_redis()
    await redis.setex(f"circuit_breaker:config:{data.endpoint}", 300, "1")

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("circuit_breaker", data.endpoint, "update")

    return config


@router.put("/circuit-breaker/configs/{config_id}", response_model=CircuitBreakerConfigResponse)
async def update_circuit_breaker_config(
    config_id: int,
    data: CircuitBreakerConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新熔断器配置"""
    result = await db.execute(
        select(CircuitBreakerConfigModel).where(CircuitBreakerConfigModel.id == config_id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="熔断器配置不存在")

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(config, key, value)
    await db.commit()
    await db.refresh(config)

    # 更新Redis缓存
    redis = await get_redis()
    await redis.delete(f"circuit_breaker:config:{config.endpoint}")
    await redis.setex(f"circuit_breaker:config:{config.endpoint}", 300, "1")

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("circuit_breaker", config.endpoint, "update")

    return config


@router.delete("/circuit-breaker/configs/{config_id}")
async def delete_circuit_breaker_config(
    config_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除熔断器配置"""
    result = await db.execute(
        select(CircuitBreakerConfigModel).where(CircuitBreakerConfigModel.id == config_id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="熔断器配置不存在")

    endpoint = config.endpoint

    # 移除内存中的熔断器实例
    CircuitBreakerManager.remove_breaker(endpoint)

    # 清除Redis缓存
    redis = await get_redis()
    await redis.delete(f"circuit_breaker:config:{endpoint}")
    await redis.delete(f"fuse:state:{endpoint}")
    await redis.delete(f"fuse:counters:{endpoint}")

    await db.delete(config)
    await db.commit()

    # 发布配置热更新通知
    await ConfigWatcher.publish_update("circuit_breaker", endpoint, "delete")

    return success(message="熔断器配置已删除")


async def _get_cb_config_from_db(endpoint: str):
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(CircuitBreakerConfigModel).where(
                CircuitBreakerConfigModel.endpoint == endpoint,
                CircuitBreakerConfigModel.enabled == True,
            )
        )
        return result.scalar_one_or_none()


@router.get("/circuit-breaker/state")
async def get_circuit_breaker_state(
    endpoint: str = Query(..., description="接口路径"),
    current_user: User = Depends(get_current_active_user),
):
    """获取指定接口的熔断器状态"""
    redis = await get_redis()
    cfg = await _get_cb_config_from_db(endpoint)
    if not cfg:
        return {"endpoint": endpoint, "state": "not_configured"}

    config = CircuitBreakerConfig(
        failure_threshold=cfg.failure_threshold,
        recovery_timeout=cfg.recovery_timeout,
        success_threshold=cfg.success_threshold,
        min_requests=cfg.min_requests,
        slow_call_threshold=cfg.slow_call_threshold,
        slow_call_rate_threshold=cfg.slow_call_rate_threshold,
    )
    breaker = await CircuitBreakerManager.get_breaker(endpoint, config, redis=redis)
    stats = await breaker.get_stats()
    if stats.get("total_requests", 0) == 0 and stats.get("state") == "closed":
        return {
            "endpoint": endpoint,
            "state": "closed",
            "failure_rate": 0.0,
            "total_requests": 0,
            "failed_requests": 0,
        }
    return stats


@router.post("/circuit-breaker/control")
async def control_circuit_breaker(
    endpoint: str = Query(..., description="接口路径"),
    action: str = Query(..., description="open/close/half_open"),
    duration: Optional[int] = Query(None, description="强制开启持续时间(秒)"),
    current_user: User = Depends(get_current_active_user),
):
    """手动控制熔断器状态"""
    from app.core.circuit_breaker import CircuitState
    redis = await get_redis()

    cfg = await _get_cb_config_from_db(endpoint)
    if not cfg:
        raise HTTPException(status_code=404, detail="该接口无熔断器配置")

    config = CircuitBreakerConfig(
        failure_threshold=cfg.failure_threshold,
        recovery_timeout=cfg.recovery_timeout,
        success_threshold=cfg.success_threshold,
        min_requests=cfg.min_requests,
        slow_call_threshold=cfg.slow_call_threshold,
        slow_call_rate_threshold=cfg.slow_call_rate_threshold,
    )
    breaker = await CircuitBreakerManager.get_breaker(endpoint, config, redis=redis)

    state_map = {
        "open": CircuitState.OPEN,
        "close": CircuitState.CLOSED,
        "half_open": CircuitState.HALF_OPEN,
    }
    target_state = state_map.get(action)
    if not target_state:
        raise HTTPException(status_code=400, detail="无效操作，支持: open/close/half_open")

    old_state = (await breaker.get_state()).value
    import time
    await redis.hset(breaker._state_key(), mapping={
        "state": target_state.value,
        "state_change_time": str(time.time()),
    })
    await redis.expire(breaker._state_key(), 300)

    await CircuitBreakerEventService.record_event(
        endpoint=endpoint,
        event_type="manual_control",
        old_state=old_state,
        new_state=action,
        detail={"action": action, "duration": duration},
    )

    return success(message=f"熔断器状态已切换为 {action}")


# ==================== 熔断器统计与事件 ====================

@router.get("/circuit-breaker/events")
async def get_circuit_breaker_events(
    endpoint: Optional[str] = Query(None, description="接口路径"),
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    limit: int = Query(100, ge=1, le=500, description="返回数量"),
    current_user: User = Depends(get_current_active_user),
):
    """查询熔断器事件"""
    events = await CircuitBreakerEventService.get_events(
        endpoint=endpoint,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
    )
    return {"total": len(events), "items": events}


@router.get("/circuit-breaker/overview")
async def get_circuit_breaker_overview(
    current_user: User = Depends(get_current_active_user),
):
    """获取所有熔断器端点概览"""
    stats = await CircuitBreakerEventService.get_all_endpoints_stats()
    return {"total": len(stats), "items": stats}
