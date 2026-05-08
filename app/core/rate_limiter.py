import asyncio
import time
import uuid
from typing import Optional
from abc import ABC, abstractmethod

import redis.asyncio as aioredis


class RateLimiter(ABC):
    """限流算法抽象基类"""

    @abstractmethod
    async def is_allowed(self, redis: aioredis.Redis, key: str, limit: int, **kwargs) -> tuple[bool, dict]:
        """返回 (是否允许, 详情信息)"""
        pass


# ==================== Lua 脚本 ====================

# 令牌桶 Lua 脚本（原子操作）
TOKEN_BUCKET_LUA = """
local tokens_key = KEYS[1]
local last_key = KEYS[2]
local capacity = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local tokens = tonumber(redis.call('GET', tokens_key)) or capacity
local last_time = tonumber(redis.call('GET', last_key)) or now

local elapsed = math.max(0, now - last_time)
tokens = math.min(capacity, tokens + elapsed * rate)

local allowed = 0
local remaining = 0

if tokens >= 1 then
    tokens = tokens - 1
    allowed = 1
    remaining = math.floor(tokens)
else
    remaining = 0
end

redis.call('SETEX', tokens_key, 60, tostring(tokens))
redis.call('SETEX', last_key, 60, tostring(now))

return {allowed, remaining}
"""

# 滑动窗口 Lua 脚本（原子操作，member 唯一化）
SLIDING_WINDOW_LUA = """
local window_key = KEYS[1]
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local member = ARGV[4]

-- 移除过期条目
redis.call('ZREMRANGEBYSCORE', window_key, 0, now - window)

-- 获取当前计数
local current_count = redis.call('ZCARD', window_key)

local allowed = 0
if current_count < limit then
    redis.call('ZADD', window_key, now, member)
    redis.call('EXPIRE', window_key, window + 1)
    allowed = 1
    current_count = current_count + 1
end

return {allowed, current_count}
"""

# 漏桶 Lua 脚本（标准漏桶算法：原子操作）
LEAKY_BUCKET_LUA = """
local water_key = KEYS[1]
local last_key = KEYS[2]
local capacity = tonumber(ARGV[1])
local leak_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local water = tonumber(redis.call('GET', water_key)) or 0
local last_time = tonumber(redis.call('GET', last_key)) or now

-- 计算漏出的水量
local elapsed = math.max(0, now - last_time)
local leaked = elapsed * leak_rate
water = math.max(0, water - leaked)

local allowed = 0
local current = math.ceil(water)

if water < capacity then
    water = water + 1
    current = math.ceil(water)
    allowed = 1
end

redis.call('SETEX', water_key, 60, tostring(water))
redis.call('SETEX', last_key, 60, tostring(now))

return {allowed, current}
"""

# 并发限流获取 Lua 脚本
CONCURRENCY_ACQUIRE_LUA = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local timeout = tonumber(ARGV[2])

local current = tonumber(redis.call('GET', key)) or 0

if current < limit then
    current = redis.call('INCR', key)
    if current == 1 then
        redis.call('EXPIRE', key, timeout)
    end
    return {1, current}
end

return {0, current}
"""


class TokenBucketRateLimiter(RateLimiter):
    """令牌桶算法（Lua 脚本原子操作）"""

    async def is_allowed(self, redis: aioredis.Redis, key: str, limit: int, burst: Optional[int] = None, **kwargs) -> tuple[bool, dict]:
        capacity = burst or limit
        rate = float(limit)

        tokens_key = f"rate_limit:tokens:{key}"
        last_key = f"rate_limit:last:{key}"
        now = time.time()

        result = await redis.eval(
            TOKEN_BUCKET_LUA, 2,
            tokens_key, last_key,
            str(capacity), str(rate), str(now)
        )

        allowed = bool(result[0])
        remaining = int(result[1])
        return allowed, {"remaining": remaining, "limit": limit}


class SlidingWindowRateLimiter(RateLimiter):
    """滑动窗口算法（Lua 脚本原子操作，member 唯一化避免碰撞）"""

    async def is_allowed(self, redis: aioredis.Redis, key: str, limit: int, window_size: int = 1, **kwargs) -> tuple[bool, dict]:
        now = int(time.time())
        window = int(window_size)
        window_key = f"rate_limit:window:{key}"
        # 使用 timestamp:uuid 保证 member 唯一性
        member = f"{now}:{uuid.uuid4().hex[:8]}"

        result = await redis.eval(
            SLIDING_WINDOW_LUA, 1,
            window_key,
            str(window), str(limit), str(now), member
        )

        allowed = bool(result[0])
        current_count = int(result[1])
        return allowed, {"current": current_count, "limit": limit}


class LeakyBucketRateLimiter(RateLimiter):
    """标准漏桶算法（Lua 脚本原子操作）
    
    标准漏桶：桶有固定容量，水以固定速率漏出，请求到达时往桶中加水。
    - 如果桶未满，请求被接受（加水）
    - 如果桶已满，请求被拒绝（溢出）
    """

    async def is_allowed(self, redis: aioredis.Redis, key: str, limit: int, **kwargs) -> tuple[bool, dict]:
        capacity = limit  # 桶容量 = 限流数
        leak_rate = float(limit)  # 漏出速率 = 每秒漏出的请求数

        water_key = f"rate_limit:leaky:water:{key}"
        last_key = f"rate_limit:leaky:last:{key}"
        now = time.time()

        result = await redis.eval(
            LEAKY_BUCKET_LUA, 2,
            water_key, last_key,
            str(capacity), str(leak_rate), str(now)
        )

        allowed = bool(result[0])
        current = int(result[1])
        return allowed, {"current": current, "limit": limit}


class ConcurrencyRateLimiter:
    """并发数限流器（带超时自动释放）"""

    # 并发请求超时时间（秒），超时后自动释放
    CONCURRENCY_TIMEOUT = 300

    async def acquire(self, redis: aioredis.Redis, key: str, limit: int) -> tuple[bool, int]:
        concurrency_key = f"rate_limit:concurrency:{key}"

        result = await redis.eval(
            CONCURRENCY_ACQUIRE_LUA, 1,
            concurrency_key,
            str(limit), str(self.CONCURRENCY_TIMEOUT)
        )

        allowed = bool(result[0])
        current = int(result[1])

        if not allowed:
            # 获取失败，不增加计数
            return False, current

        return True, current

    async def release(self, redis: aioredis.Redis, key: str):
        """释放并发槽位"""
        concurrency_key = f"rate_limit:concurrency:{key}"
        current = await redis.get(concurrency_key)
        if current and int(current) > 0:
            await redis.decr(concurrency_key)


class RateLimiterFactory:
    """限流算法工厂"""

    _limiters = {
        "token_bucket": TokenBucketRateLimiter(),
        "sliding_window": SlidingWindowRateLimiter(),
        "leaky_bucket": LeakyBucketRateLimiter(),
    }

    @classmethod
    def get_limiter(cls, algorithm: str) -> RateLimiter:
        limiter = cls._limiters.get(algorithm)
        if not limiter:
            return cls._limiters["token_bucket"]
        return limiter


rate_limiter_factory = RateLimiterFactory()
