"""系统状态与监控接口"""
import time
from fastapi import APIRouter, Depends, Query
from typing import Optional, Dict, Any

from app.core.config import settings
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User

router = APIRouter()


@router.get("/system/status", dependencies=[Depends(require_permission("gateway:admin"))])
async def get_system_status(
    current_user: User = Depends(get_current_active_user),
):
    """获取网关系统状态概览（P1-9）"""
    import psutil
    import os
    from datetime import datetime

    # 系统资源状态
    process = psutil.Process(os.getpid())
    cpu_percent = process.cpu_percent(interval=0.1)
    memory_info = process.memory_info()

    # 中间件状态
    middleware_status = {
        "audit_log": settings.AUDIT_LOG_ENABLED,
        "auth": settings.AUTH_ENABLED,
        "rate_limit": settings.RATE_LIMIT_ENABLED,
        "routing": settings.ROUTING_ENABLED,
        "metrics": settings.METRICS_ENABLED,
    }

    # 存储连接状态（尝试连接测试）
    storage_status = {}
    try:
        from app.core.redis_client import get_redis
        redis = await get_redis()
        await redis.ping()
        storage_status["redis"] = "connected"
    except Exception as e:
        storage_status["redis"] = f"disconnected: {str(e)}"

    try:
        from app.core.database import engine
        async with engine.connect():
            storage_status["database"] = "connected"
    except Exception as e:
        storage_status["database"] = f"disconnected: {str(e)}"

    try:
        from app.core.elasticsearch import get_es_client
        es = await get_es_client()
        if es:
            storage_status["elasticsearch"] = "connected"
        else:
            storage_status["elasticsearch"] = "not_configured"
    except Exception as e:
        storage_status["elasticsearch"] = f"disconnected: {str(e)}"

    # 动态路由状态
    routing_status = {}
    try:
        from app.core.dynamic_router_registry import dynamic_router_registry
        routing_status = {
            "route_count": dynamic_router_registry.route_count,
            "is_loaded": dynamic_router_registry.is_loaded,
            "has_app_binding": dynamic_router_registry._app is not None,
        }
    except Exception as e:
        routing_status["error"] = str(e)

    return {
        "app": {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "debug": settings.DEBUG,
            "uptime_seconds": round(time.time() - getattr(__import__('app.main'), '_start_time', time.time()), 1),
        },
        "system": {
            "cpu_percent": cpu_percent,
            "memory_rss_mb": round(memory_info.rss / 1024 / 1024, 2),
            "memory_vms_mb": round(memory_info.vms / 1024 / 1024, 2),
        },
        "middleware": middleware_status,
        "storage": storage_status,
        "routing": routing_status,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/routing/stats", dependencies=[Depends(require_permission("gateway:admin"))])
async def get_routing_stats(
    start_time: Optional[str] = Query(None, description="开始时间(ISO格式)"),
    end_time: Optional[str] = Query(None, description="结束时间(ISO格式)"),
    endpoint: Optional[str] = Query(None, description="接口路径"),
    current_user: User = Depends(get_current_active_user),
):
    """获取路由统计信息（P1-9）"""
    try:
        from app.services.stats_service import RoutingStatsService
        stats = await RoutingStatsService.get_stats(
            start_time=start_time,
            end_time=end_time,
            endpoint=endpoint,
        )
        return stats
    except Exception as e:
        # 简单实现返回
        return {
            "status": "not_implemented",
            "message": "完整统计服务需补充实现",
            "error": str(e),
            "placeholder": True,
        }
