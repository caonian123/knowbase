"""运行时统计服务
提供限流、熔断器的运行时统计数据
"""
import json
import time
import logging
from typing import Optional
from datetime import datetime, timezone

from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)


class RateLimitStatsService:
    """限流统计服务"""

    @staticmethod
    async def record_request(
        endpoint: str,
        user_id: Optional[str] = None,
        client_ip: Optional[str] = None,
        allowed: bool = True,
    ):
        """记录一次限流检查结果"""
        redis = await get_redis()
        now = datetime.now(timezone.utc)
        hour_key = now.strftime("%Y%m%d%H")
        day_key = now.strftime("%Y%m%d")

        # 按小时统计
        stats_key = f"rate_limit:stats:hourly:{hour_key}"
        pipe = redis.pipeline()
        pipe.hincrby(stats_key, "total_requests", 1)
        if allowed:
            pipe.hincrby(stats_key, "allowed_requests", 1)
        else:
            pipe.hincrby(stats_key, "rejected_requests", 1)
        pipe.expire(stats_key, 7200)  # 2小时过期
        await pipe.execute()

        # 按接口统计
        endpoint_stats_key = f"rate_limit:stats:endpoint:{endpoint}:{hour_key}"
        pipe = redis.pipeline()
        pipe.hincrby(endpoint_stats_key, "total", 1)
        if allowed:
            pipe.hincrby(endpoint_stats_key, "allowed", 1)
        else:
            pipe.hincrby(endpoint_stats_key, "rejected", 1)
        pipe.expire(endpoint_stats_key, 7200)
        await pipe.execute()

    @staticmethod
    async def get_stats(
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        endpoint: Optional[str] = None,
    ) -> dict:
        """获取限流统计"""
        redis = await get_redis()

        total_requests = 0
        allowed_requests = 0
        rejected_requests = 0
        time_series = []

        # 扫描小时级统计
        now = datetime.now(timezone.utc)
        # 默认统计最近24小时
        for i in range(24):
            hour = now.replace(minute=0, second=0, microsecond=0)
            from datetime import timedelta
            hour = hour - timedelta(hours=i)
            hour_key = hour.strftime("%Y%m%d%H")

            if endpoint:
                stats_key = f"rate_limit:stats:endpoint:{endpoint}:{hour_key}"
            else:
                stats_key = f"rate_limit:stats:hourly:{hour_key}"

            data = await redis.hgetall(stats_key)
            if data:
                total = int(data.get("total_requests", data.get("total", 0)))
                allowed = int(data.get("allowed_requests", data.get("allowed", 0)))
                rejected = int(data.get("rejected_requests", data.get("rejected", 0)))

                total_requests += total
                allowed_requests += allowed
                rejected_requests += rejected

                time_series.append({
                    "timestamp": hour.isoformat(),
                    "total": total,
                    "allowed": allowed,
                    "rejected": rejected,
                })

        rejection_rate = (
            round(rejected_requests / total_requests, 4)
            if total_requests > 0
            else 0.0
        )

        return {
            "total_requests": total_requests,
            "allowed_requests": allowed_requests,
            "rejected_requests": rejected_requests,
            "rejection_rate": rejection_rate,
            "time_series": list(reversed(time_series)),
        }


class CircuitBreakerEventService:
    """熔断器事件服务"""

    @staticmethod
    async def record_event(
        endpoint: str,
        event_type: str,
        old_state: Optional[str] = None,
        new_state: Optional[str] = None,
        detail: Optional[dict] = None,
    ):
        """记录熔断器事件"""
        redis = await get_redis()

        event = {
            "endpoint": endpoint,
            "event_type": event_type,
            "old_state": old_state or "",
            "new_state": new_state or "",
            "detail": json.dumps(detail or {}),
            "timestamp": time.time(),
        }

        # 写入事件列表（最近1000条）
        events_key = f"circuit_breaker:events:{endpoint}"
        await redis.lpush(events_key, json.dumps(event, default=str))
        await redis.ltrim(events_key, 0, 999)
        await redis.expire(events_key, 86400)  # 24小时过期

        # 同时写入全局事件列表
        global_key = "circuit_breaker:events:global"
        await redis.lpush(global_key, json.dumps(event, default=str))
        await redis.ltrim(global_key, 0, 1999)
        await redis.expire(global_key, 86400)

    @staticmethod
    async def get_events(
        endpoint: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 100,
    ) -> list:
        """获取熔断器事件列表"""
        redis = await get_redis()

        if endpoint:
            events_key = f"circuit_breaker:events:{endpoint}"
        else:
            events_key = "circuit_breaker:events:global"

        raw_events = await redis.lrange(events_key, 0, limit - 1)
        events = []
        for raw in raw_events:
            try:
                event = json.loads(raw)
                # 时间范围过滤
                if start_time or end_time:
                    event_ts = event.get("timestamp", 0)
                    if start_time:
                        start_ts = datetime.fromisoformat(start_time).timestamp()
                        if event_ts < start_ts:
                            continue
                    if end_time:
                        end_ts = datetime.fromisoformat(end_time).timestamp()
                        if event_ts > end_ts:
                            continue
                # 解析detail
                if isinstance(event.get("detail"), str):
                    try:
                        event["detail"] = json.loads(event["detail"])
                    except (json.JSONDecodeError, TypeError):
                        pass
                # 格式化时间戳
                if "timestamp" in event:
                    event["timestamp_iso"] = datetime.fromtimestamp(
                        event["timestamp"], tz=timezone.utc
                    ).isoformat()
                events.append(event)
            except (json.JSONDecodeError, TypeError):
                pass

        return events

    @staticmethod
    async def get_all_endpoints_stats() -> list:
        """获取所有熔断器端点的统计摘要"""
        from app.core.circuit_breaker import CircuitBreakerManager

        redis = await get_redis()
        return await CircuitBreakerManager.get_all_stats(redis=redis)
