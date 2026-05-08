"""降级策略执行器服务
支持三种策略: default_response（默认响应）、retry（重试）、async_buffer（异步缓冲）
"""
import asyncio
import json
import logging
import time
import random
from typing import Optional, Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.redis_client import get_redis
from app.models.fallback_config import FallbackConfig

logger = logging.getLogger(__name__)


def _parse_jsonb(value, default=None):
    """确保 JSONB 字段为 dict 类型（兼容 asyncpg 返回 str 的情况）"""
    if value is None:
        return default if default is not None else {}
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return default if default is not None else {}
    return value


class FallbackExecutor:
    """降级策略执行器基类"""

    async def execute(self, request, endpoint: str, reason: str, **kwargs) -> Optional[dict]:
        raise NotImplementedError


class DefaultResponseExecutor(FallbackExecutor):
    """默认响应策略 - 直接返回预设响应"""

    def __init__(self, default_response: Optional[dict] = None):
        self.default_response = default_response or {
            "code": 200,
            "message": "Service temporarily unavailable",
            "data": None,
        }

    async def execute(self, request, endpoint: str, reason: str, **kwargs) -> dict:
        logger.info(f"Fallback[default_response] triggered for {endpoint}, reason: {reason}")
        return self.default_response


class RetryExecutor(FallbackExecutor):
    """重试策略 - 对上游服务进行重试

    支持三种退避策略:
    - fixed: 固定间隔
    - exponential: 指数退避
    - random: 随机间隔
    """

    def __init__(
        self,
        retry_times: int = 3,
        retry_interval: int = 1000,
        retry_backoff: str = "exponential",
        retry_max_interval: int = 10000,
    ):
        self.retry_times = retry_times
        self.retry_interval = retry_interval  # 毫秒
        self.retry_backoff = retry_backoff
        self.retry_max_interval = retry_max_interval  # 毫秒

    def _get_wait_time(self, attempt: int) -> float:
        """计算第 attempt 次重试的等待时间（秒）"""
        if self.retry_backoff == "fixed":
            wait_ms = self.retry_interval
        elif self.retry_backoff == "exponential":
            wait_ms = min(
                self.retry_interval * (2 ** attempt),
                self.retry_max_interval,
            )
        elif self.retry_backoff == "random":
            wait_ms = random.randint(
                self.retry_interval,
                min(self.retry_interval * 3, self.retry_max_interval),
            )
        else:
            wait_ms = self.retry_interval
        return wait_ms / 1000.0

    async def execute(self, request, endpoint: str, reason: str, **kwargs) -> Optional[dict]:
        logger.info(
            f"Fallback[retry] triggered for {endpoint}, reason: {reason}, "
            f"max_retries={self.retry_times}, backoff={self.retry_backoff}"
        )

        import aiohttp

        target_node = kwargs.get("target_node")
        if not target_node:
            logger.warning("Retry fallback: no target_node provided, skipping retry")
            return None

        for attempt in range(self.retry_times):
            wait_time = self._get_wait_time(attempt)
            await asyncio.sleep(wait_time)

            try:
                target_url = f"{target_node.get('address', '')}{request.url.path}"
                async with aiohttp.ClientSession() as session:
                    body = await request.body()
                    async with session.request(
                        method=request.method,
                        url=target_url,
                        headers={
                            k: v
                            for k, v in request.headers.items()
                            if k.lower() not in ["host", "content-length"]
                        },
                        params=request.query_params,
                        data=body,
                        timeout=aiohttp.ClientTimeout(total=30),
                    ) as resp:
                        if resp.status < 500:
                            body_bytes = await resp.read()
                            return {
                                "status_code": resp.status,
                                "body": body_bytes,
                                "headers": dict(resp.headers),
                            }
                        logger.warning(
                            f"Retry attempt {attempt + 1}/{self.retry_times} "
                            f"for {endpoint} returned {resp.status}"
                        )
            except Exception as e:
                logger.warning(
                    f"Retry attempt {attempt + 1}/{self.retry_times} "
                    f"for {endpoint} failed: {e}"
                )

        logger.error(f"All {self.retry_times} retry attempts failed for {endpoint}")
        return None


class AsyncBufferExecutor(FallbackExecutor):
    """异步缓冲策略 - 将请求暂存Redis队列，后续异步处理

    适用于写操作（如提交订单、发送消息等），即使后端暂时不可用，
    也能保证请求不丢失，等后端恢复后异步处理。
    """

    def __init__(self, buffer_queue_size: int = 1000):
        self.buffer_queue_size = buffer_queue_size

    async def execute(self, request, endpoint: str, reason: str, **kwargs) -> dict:
        logger.info(f"Fallback[async_buffer] triggered for {endpoint}, reason: {reason}")

        redis = await get_redis()
        queue_key = f"fallback:async_buffer:{endpoint}"

        # 检查队列长度
        queue_len = await redis.llen(queue_key)
        if queue_len >= self.buffer_queue_size:
            logger.warning(
                f"Async buffer for {endpoint} is full ({queue_len}/{self.buffer_queue_size})"
            )
            return {
                "code": 503,
                "message": "Service temporarily unavailable, buffer queue is full",
                "data": None,
            }

        # 读取请求体
        body = ""
        try:
            body_bytes = await request.body()
            body = body_bytes.decode("utf-8")[:10000]
        except Exception:
            pass

        # 构建缓冲消息
        buffer_item = {
            "request_id": getattr(request.state, "request_id", ""),
            "endpoint": endpoint,
            "method": request.method,
            "path": str(request.url.path),
            "query": str(request.query_params),
            "headers": {
                k: v
                for k, v in request.headers.items()
                if k.lower() not in ["authorization", "cookie"]
            },
            "body": body,
            "user_id": getattr(request.state, "user_id", None),
            "reason": reason,
            "queued_at": time.time(),
        }

        # 推入Redis List
        await redis.lpush(queue_key, json.dumps(buffer_item, default=str))
        # 设置过期时间（24小时）
        await redis.expire(queue_key, 86400)

        return {
            "code": 202,
            "message": "Request buffered for async processing",
            "data": {
                "endpoint": endpoint,
                "queue_position": queue_len + 1,
                "estimated_delay": "pending recovery",
            },
        }


class FallbackService:
    """降级策略服务 - 根据配置加载并执行降级策略"""

    def __init__(self, db: Optional[AsyncSession] = None):
        self.db = db

    async def get_config(self, endpoint: str) -> Optional[FallbackConfig]:
        """获取降级配置"""
        if not self.db:
            return None
        result = await self.db.execute(
            select(FallbackConfig).where(
                FallbackConfig.endpoint == endpoint,
                FallbackConfig.enabled == True,
            )
        )
        return result.scalar_one_or_none()

    async def get_executor(self, endpoint: str) -> Optional[FallbackExecutor]:
        """获取降级执行器"""
        # 先查Redis缓存
        redis = await get_redis()
        cache_key = f"fallback:config:{endpoint}"
        cached = await redis.get(cache_key)

        config_data = None
        if cached:
            try:
                config_data = json.loads(cached)
            except (json.JSONDecodeError, TypeError):
                pass

        # 缓存未命中，查数据库
        if not config_data:
            config = await self.get_config(endpoint)
            if not config:
                return None
            config_data = {
                "strategy": config.strategy,
                "default_response": _parse_jsonb(config.default_response),
                "retry_times": config.retry_times,
                "retry_interval": config.retry_interval,
                "retry_backoff": config.retry_backoff,
                "retry_max_interval": config.retry_max_interval,
                "buffer_queue_size": config.buffer_queue_size,
            }
            # 写入缓存
            await redis.setex(cache_key, 300, json.dumps(config_data, default=str))

        strategy = config_data.get("strategy", "default_response")

        if strategy == "default_response":
            return DefaultResponseExecutor(
                default_response=config_data.get("default_response")
            )
        elif strategy == "retry":
            return RetryExecutor(
                retry_times=config_data.get("retry_times", 3),
                retry_interval=config_data.get("retry_interval", 1000),
                retry_backoff=config_data.get("retry_backoff", "exponential"),
                retry_max_interval=config_data.get("retry_max_interval", 10000),
            )
        elif strategy == "async_buffer":
            return AsyncBufferExecutor(
                buffer_queue_size=config_data.get("buffer_queue_size", 1000)
            )

        return DefaultResponseExecutor()

    async def execute_fallback(
        self, request, endpoint: str, reason: str, **kwargs
    ) -> Optional[dict]:
        """执行降级策略"""
        try:
            executor = await self.get_executor(endpoint)
            if executor:
                return await executor.execute(request, endpoint, reason, **kwargs)
        except Exception as e:
            logger.error(f"Fallback execution failed for {endpoint}: {e}")

        # 默认降级响应
        return {
            "code": 503,
            "message": "Service temporarily unavailable",
            "data": {"endpoint": endpoint, "reason": reason},
        }

    @staticmethod
    async def get_buffered_requests(endpoint: str, limit: int = 50) -> list:
        """获取异步缓冲队列中的请求列表"""
        redis = await get_redis()
        queue_key = f"fallback:async_buffer:{endpoint}"
        items = await redis.lrange(queue_key, 0, limit - 1)
        result = []
        for item in items:
            try:
                result.append(json.loads(item))
            except (json.JSONDecodeError, TypeError):
                pass
        return result

    @staticmethod
    async def get_buffer_queue_size(endpoint: str) -> int:
        """获取异步缓冲队列长度"""
        redis = await get_redis()
        queue_key = f"fallback:async_buffer:{endpoint}"
        return await redis.llen(queue_key)
