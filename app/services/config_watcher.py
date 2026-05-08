"""配置热更新服务
通过 Redis Pub/Sub 实现配置变更通知，各网关实例订阅频道并刷新本地缓存
"""
import asyncio
import json
import logging
from typing import Callable, Optional

import redis.asyncio as aioredis

from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)


class ConfigWatcher:
    """配置热更新监听器

    订阅 Redis Pub/Sub 频道，接收配置变更通知后刷新本地缓存。

    频道约定:
    - config:update:rate_limit     # 限流配置变更
    - config:update:circuit_breaker # 熔断器配置变更
    - config:update:fallback       # 降级配置变更
    - config:update:auth           # 认证配置变更
    - config:update:routing        # 路由配置变更
    """

    # 配置更新频道前缀
    CHANNEL_PREFIX = "config:update"

    # 支持的配置类型（已添加 routing）
    CONFIG_TYPES = {"rate_limit", "circuit_breaker", "fallback", "auth", "routing"}

    def __init__(self):
        self._pubsub: Optional[aioredis.client.PubSub] = None
        self._running = False
        self._handlers: dict[str, list[Callable]] = {}
        self._task: Optional[asyncio.Task] = None

    def register_handler(self, config_type: str, handler: Callable):
        """注册配置变更处理器

        Args:
            config_type: 配置类型 (rate_limit/circuit_breaker/fallback/auth/routing)
            handler: 异步回调函数，接收 (config_key: str, action: str) 参数
        """
        if config_type not in self.CONFIG_TYPES:
            logger.warning(f"Unknown config type: {config_type}")
            return
        if config_type not in self._handlers:
            self._handlers[config_type] = []
        self._handlers[config_type].append(handler)

    async def start(self):
        """启动配置监听"""
        if self._running:
            return

        self._running = True
        redis = await get_redis()
        self._pubsub = redis.pubsub()

        # 订阅所有配置更新频道
        channels = [f"{self.CHANNEL_PREFIX}:{t}" for t in self.CONFIG_TYPES]
        await self._pubsub.subscribe(*channels)

        self._task = asyncio.create_task(self._listen_loop())
        logger.info(f"ConfigWatcher started, subscribed to: {channels}")

    async def stop(self):
        """停止配置监听"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._pubsub:
            await self._pubsub.unsubscribe()
            await self._pubsub.close()
        logger.info("ConfigWatcher stopped")

    async def _listen_loop(self):
        """监听循环"""
        while self._running:
            try:
                message = await self._pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )
                if message and message["type"] == "message":
                    await self._handle_message(message)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"ConfigWatcher listen error: {e}")
                await asyncio.sleep(1)

    async def _handle_message(self, message: dict):
        """处理配置变更消息"""
        channel = message.get("channel", "")
        if isinstance(channel, bytes):
            channel = channel.decode("utf-8")

        data = message.get("data", b"{}")
        if isinstance(data, bytes):
            data = data.decode("utf-8")

        try:
            payload = json.loads(data)
        except (json.JSONDecodeError, TypeError):
            logger.warning(f"Invalid config update message on {channel}: {data}")
            return

        # 解析配置类型
        # channel格式: config:update:{config_type}
        parts = channel.split(":")
        if len(parts) < 3:
            return

        config_type = parts[2]
        config_key = payload.get("config_key", "")
        action = payload.get("action", "update")  # update / delete

        logger.info(
            f"Config update received: type={config_type}, key={config_key}, action={action}"
        )

        # 调用注册的处理器
        handlers = self._handlers.get(config_type, [])
        for handler in handlers:
            try:
                await handler(config_key, action)
            except Exception as e:
                logger.error(f"Config handler error for {config_type}/{config_key}: {e}")

        # 刷新Redis缓存
        await self._invalidate_cache(config_type, config_key, action)

        # 执行实际的内存状态刷新
        await self._refresh_memory_state(config_type, config_key, action)

    async def _invalidate_cache(
        self, config_type: str, config_key: str, action: str
    ):
        """刷新Redis缓存"""
        redis = await get_redis()

        if config_type == "rate_limit":
            cache_key = f"rate_limit:config:{config_key}"
            if action == "delete":
                await redis.delete(cache_key)
            else:
                # 删除旧缓存，下次请求时从DB重新加载
                await redis.delete(cache_key)

        elif config_type == "circuit_breaker":
            # 熔断器配置变更时同步Redis状态
            state_key = f"fuse:state:{config_key}"
            counters_key = f"fuse:counters:{config_key}"
            config_cache_key = f"circuit_breaker:config:{config_key}"
            if action == "delete":
                await redis.delete(state_key)
                await redis.delete(counters_key)
                await redis.delete(config_cache_key)
            else:
                await redis.delete(config_cache_key)

        elif config_type == "fallback":
            cache_key = f"fallback:config:{config_key}"
            if action == "delete":
                await redis.delete(cache_key)
            else:
                await redis.delete(cache_key)

        elif config_type == "auth":
            # 认证配置变更 - 清除权限缓存
            if config_key.startswith("user:"):
                user_id = config_key.split(":", 1)[1]
                await redis.delete(f"auth:user_permissions:{user_id}")
            elif config_key == "ip_list":
                # IP黑白名单变更，通知刷新缓存
                pass
            # 更新配置版本号
            await redis.incr("auth:config:version")

        elif config_type == "routing":
            # 路由配置变更 - 清除路由缓存
            if config_key.startswith("pool:"):
                service_name = config_key.split(":", 1)[1]
                await redis.delete(f"routing:pool:{service_name}")
            else:
                # 清除所有路由缓存
                cursor = 0
                while True:
                    cursor, keys = await redis.scan(cursor, match="routing:pool:*", count=100)
                    if keys:
                        await redis.delete(*keys)
                    if cursor == 0:
                        break

    async def _refresh_memory_state(self, config_type: str, config_key: str, action: str):
        """刷新内存中的限流配置、熔断器状态等"""
        try:
            if config_type == "rate_limit":
                # 限流配置变更 - 缓存已在 _invalidate_cache 中清除
                # 下次请求时自动从数据库重新加载
                logger.info(f"Rate limit config refreshed: {config_key}")

            elif config_type == "circuit_breaker":
                # 熔断器配置变更 - 重新加载熔断器实例
                from app.core.circuit_breaker import CircuitBreakerManager
                if action == "delete":
                    CircuitBreakerManager.remove_breaker(config_key)
                else:
                    # 从数据库重新加载配置并重建熔断器
                    from app.core.database import AsyncSessionLocal
                    from app.models.circuit_breaker_config import CircuitBreakerConfig as CBConfigModel
                    from app.core.circuit_breaker import CircuitBreakerConfig
                    from sqlalchemy import select

                    async with AsyncSessionLocal() as db:
                        result = await db.execute(
                            select(CBConfigModel).where(
                                CBConfigModel.endpoint == config_key,
                                CBConfigModel.enabled == True
                            )
                        )
                        cfg = result.scalar_one_or_none()

                    if cfg:
                        new_config = CircuitBreakerConfig(
                            failure_threshold=cfg.failure_threshold,
                            recovery_timeout=cfg.recovery_timeout,
                            success_threshold=cfg.success_threshold,
                            min_requests=cfg.min_requests,
                            slow_call_threshold=cfg.slow_call_threshold,
                            slow_call_rate_threshold=cfg.slow_call_rate_threshold,
                        )
                        redis = await get_redis()
                        await CircuitBreakerManager.reload_breaker(config_key, new_config, redis)
                    else:
                        CircuitBreakerManager.remove_breaker(config_key)

                logger.info(f"Circuit breaker config refreshed: {config_key}")

            elif config_type == "fallback":
                # 降级配置变更 - 缓存已在 _invalidate_cache 中清除
                logger.info(f"Fallback config refreshed: {config_key}")

            elif config_type == "routing":
                # 路由配置变更 - 重新加载路由匹配器
                from app.core.route_matcher import route_matcher
                await route_matcher.reload()

                # 清除服务发现缓存
                from app.services.service_discovery import ServiceDiscovery
                if config_key.startswith("pool:"):
                    service_name = config_key.split(":", 1)[1]
                    await ServiceDiscovery.invalidate_pool_cache(service_name)
                else:
                    logger.info("Full routing config reload triggered")

                logger.info(f"Routing config refreshed: {config_key}")

        except Exception as e:
            logger.error(f"Failed to refresh memory state for {config_type}/{config_key}: {e}")

    @staticmethod
    async def publish_update(config_type: str, config_key: str, action: str = "update"):
        """发布配置变更通知

        Args:
            config_type: 配置类型
            config_key: 配置键
            action: 操作类型 (update/delete)
        """
        redis = await get_redis()
        channel = f"{ConfigWatcher.CHANNEL_PREFIX}:{config_type}"
        payload = json.dumps({
            "config_key": config_key,
            "action": action,
            "timestamp": __import__("time").time(),
        })
        await redis.publish(channel, payload)
        logger.info(f"Published config update: {channel} key={config_key} action={action}")


# 全局配置监听器实例
config_watcher = ConfigWatcher()
