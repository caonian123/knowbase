"""网关管理接口 - Prometheus 指标端点

Phase 6: 监控与可观测性
提供 /metrics 端点供 Prometheus 抓取，以及网关运行状态概览接口。
"""
import logging
import time
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.metrics import get_metrics, get_metrics_content_type
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/metrics", summary="Prometheus 指标端点", include_in_schema=False)
async def prometheus_metrics():
    """Prometheus 指标抓取端点（无需认证，由 Prometheus 直接访问）"""
    if not settings.METRICS_ENABLED:
        return Response(content="", media_type="text/plain")
    content = get_metrics()
    return Response(content=content, media_type=get_metrics_content_type())


@router.get("/gateway/monitoring/overview", summary="网关监控概览")
async def get_monitoring_overview(
    current_user: User = Depends(require_permission("gateway:read")),
):
    """获取网关运行状态概览（用于前端 Dashboard）"""
    from app.core.redis_client import get_redis
    from app.core.metrics import gateway_requests_total, rate_limit_rejected_total, REGISTRY

    overview = {
        "uptime_seconds": 0,
        "total_requests": 0,
        "middleware_status": {
            "audit_log": settings.AUDIT_LOG_ENABLED,
            "auth": settings.AUTH_ENABLED,
            "rate_limit": settings.RATE_LIMIT_ENABLED,
            "routing": settings.ROUTING_ENABLED,
            "metrics": settings.METRICS_ENABLED,
        },
        "storage_status": {},
        "circuit_breakers": {},
        "rate_limit_summary": {},
        "service_nodes": {},
    }

    try:
        import app.main as main_module
        overview["uptime_seconds"] = round(time.time() - getattr(main_module, '_start_time', time.time()), 1)
    except Exception:
        pass

    try:
        prom_requests_total = 0
        for metric in REGISTRY.collect():
            if metric.name == "gateway_requests_total":
                for sample in metric.samples:
                    prom_requests_total += int(sample.value)
        overview["total_requests"] = prom_requests_total
    except Exception:
        pass

    try:
        redis = await get_redis()

        # 熔断器概览
        from app.core.circuit_breaker import CircuitBreakerManager
        cb_stats = await CircuitBreakerManager.get_all_stats(redis=redis)
        overview["circuit_breakers"] = {
            "total": len(cb_stats),
            "open": sum(1 for s in cb_stats if s.get("state") == "open"),
            "half_open": sum(1 for s in cb_stats if s.get("state") == "half_open"),
            "closed": sum(1 for s in cb_stats if s.get("state") == "closed"),
            "details": cb_stats[:10],
        }

        # 限流概览（从 Redis 统计）
        rate_limit_keys = []
        async for key in redis.scan_iter("rate_limit:stats:hourly:*"):
            rate_limit_keys.append(key)

        total_rejected = 0
        total_allowed = 0
        for key in rate_limit_keys[:24]:
            data = await redis.hgetall(key)
            total_allowed += int(data.get("allowed_requests", data.get("allowed", 0)))
            total_rejected += int(data.get("rejected_requests", data.get("rejected", 0)))

        # 从 Prometheus 获取更精确的限流拒绝总量
        prom_rejected_total = 0
        try:
            for metric in REGISTRY.collect():
                if metric.name == "rate_limit_rejected_total":
                    for sample in metric.samples:
                        prom_rejected_total += int(sample.value)
        except Exception:
            pass

        rl_total = total_allowed + total_rejected
        effective_total = overview["total_requests"] if overview["total_requests"] > 0 else rl_total
        effective_rejected = prom_rejected_total if prom_rejected_total > 0 else total_rejected

        if overview["total_requests"] > 0:
            pass
        elif rl_total > 0:
            overview["total_requests"] = rl_total
        else:
            try:
                from app.core.database import get_db
                from sqlalchemy import text
                async for db_session in get_db():
                    result = await db_session.execute(text("SELECT COUNT(*) FROM audit_logs_hot"))
                    row = result.scalar()
                    if row and row > 0:
                        overview["total_requests"] = row
            except Exception:
                pass

        overview["rate_limit_summary"] = {
            "total_allowed": total_allowed,
            "total_rejected": total_rejected,
            "rejection_rate": round(effective_rejected / effective_total, 4) if effective_total > 0 else 0,
        }

        # 存储连接状态
        storage_status = {}
        try:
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

        overview["storage_status"] = storage_status

        # 服务节点概览
        from app.services.service_discovery import ServiceDiscovery
        node_keys = []
        async for key in redis.scan_iter("service:discovery:*"):
            node_keys.append(key)
        overview["service_nodes"]["registered_services"] = len(set(k.split(":")[-1] for k in node_keys if k))

    except Exception as e:
        logger.warning(f"Failed to collect monitoring overview: {e}")

    return overview


@router.get("/gateway/monitoring/rate-limit-realtime", summary="限流实时统计")
async def get_rate_limit_realtime(
    hours: int = Query(24, ge=1, le=72, description="统计最近N小时"),
    current_user: User = Depends(require_permission("gateway:read")),
):
    """获取限流实时统计数据"""
    from app.services.stats_service import RateLimitStatsService
    return await RateLimitStatsService.get_stats()


@router.get("/gateway/monitoring/circuit-breaker-realtime", summary="熔断器实时状态")
async def get_circuit_breaker_realtime(
    current_user: User = Depends(require_permission("gateway:read")),
):
    """获取熔断器实时状态"""
    from app.services.stats_service import CircuitBreakerEventService
    events = await CircuitBreakerEventService.get_events(limit=50)
    overview = await CircuitBreakerEventService.get_all_endpoints_stats()
    return {"events": events, "overview": overview}
