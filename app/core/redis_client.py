import json
import redis.asyncio as aioredis
from typing import Optional, Any

from app.core.config import settings

# 全局Redis连接池
_redis_pool: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    """获取Redis连接（单例）"""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            max_connections=100
        )
    return _redis_pool


async def close_redis():
    """关闭Redis连接"""
    global _redis_pool
    if _redis_pool:
        await _redis_pool.close()
        _redis_pool = None


class RedisCache:
    """Redis缓存封装"""

    def __init__(self, redis: aioredis.Redis):
        self.redis = redis

    async def get(self, key: str) -> Optional[str]:
        return await self.redis.get(key)

    async def set(self, key: str, value: str, ttl: int = 300):
        await self.redis.setex(key, ttl, value)

    async def delete(self, key: str):
        await self.redis.delete(key)

    async def sadd(self, key: str, *members):
        await self.redis.sadd(key, *members)

    async def smembers(self, key: str) -> set:
        result = await self.redis.smembers(key)
        return result or set()

    async def sismember(self, key: str, member: str) -> bool:
        return await self.redis.sismember(key, member)

    async def srem(self, key: str, *members):
        await self.redis.srem(key, *members)

    async def incr(self, key: str) -> int:
        return await self.redis.incr(key)

    async def expire(self, key: str, ttl: int):
        await self.redis.expire(key, ttl)

    async def get_json(self, key: str) -> Optional[Any]:
        val = await self.redis.get(key)
        if val:
            return json.loads(val)
        return None

    async def set_json(self, key: str, value: Any, ttl: int = 300):
        await self.redis.setex(key, ttl, json.dumps(value, default=str))

    async def publish(self, channel: str, message: str):
        await self.redis.publish(channel, message)
