import time
import asyncio
from enum import Enum
from typing import Optional, Callable, Dict, List
from dataclasses import dataclass

import redis.asyncio as aioredis


class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreakerConfig:
    failure_threshold: float = 0.5
    recovery_timeout: int = 60
    success_threshold: int = 5
    min_requests: int = 10
    slow_call_threshold: Optional[int] = None  # 慢调用阈值(ms)
    slow_call_rate_threshold: Optional[float] = None  # 慢调用比率阈值


# ==================== 熔断器 Lua 脚本（原子操作）====================

# 记录成功 Lua 脚本
CB_RECORD_SUCCESS_LUA = """
local state_key = KEYS[1]
local counters_key = KEYS[2]
local success_threshold = tonumber(ARGV[1])
local now = tonumber(ARGV[2])

local state = redis.call('HGET', state_key, 'state') or 'closed'
local total_requests = tonumber(redis.call('HGET', counters_key, 'total_requests')) or 0
local failure_count = tonumber(redis.call('HGET', counters_key, 'failure_count')) or 0
local success_count = tonumber(redis.call('HGET', counters_key, 'success_count')) or 0
local slow_call_count = tonumber(redis.call('HGET', counters_key, 'slow_call_count')) or 0
local duration_ms = tonumber(ARGV[3]) or 0

total_requests = total_requests + 1

-- 检查是否为慢调用
if ARGV[4] == '1' and duration_ms > 0 then
    local threshold = tonumber(ARGV[5]) or 0
    if threshold > 0 and duration_ms > threshold then
        slow_call_count = slow_call_count + 1
    end
end

if state == 'half_open' then
    success_count = success_count + 1
    failure_count = math.max(0, failure_count - 1)
    if success_count >= success_threshold then
        state = 'closed'
        total_requests = 0
        failure_count = 0
        success_count = 0
        slow_call_count = 0
    end
elseif state == 'closed' then
    failure_count = math.max(0, failure_count - 1)
end

redis.call('HMSET', state_key, 'state', state, 'state_change_time', now)
redis.call('EXPIRE', state_key, 300)
redis.call('HMSET', counters_key,
    'total_requests', total_requests,
    'failure_count', failure_count,
    'success_count', success_count,
    'slow_call_count', slow_call_count)
redis.call('EXPIRE', counters_key, 300)

return {state, total_requests, failure_count, success_count, slow_call_count}
"""

# 记录失败 Lua 脚本
CB_RECORD_FAILURE_LUA = """
local state_key = KEYS[1]
local counters_key = KEYS[2]
local failure_threshold = tonumber(ARGV[1])
local min_requests = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local slow_call_rate_threshold = tonumber(ARGV[4]) or 0

local state = redis.call('HGET', state_key, 'state') or 'closed'
local total_requests = tonumber(redis.call('HGET', counters_key, 'total_requests')) or 0
local failure_count = tonumber(redis.call('HGET', counters_key, 'failure_count')) or 0
local success_count = tonumber(redis.call('HGET', counters_key, 'success_count')) or 0
local slow_call_count = tonumber(redis.call('HGET', counters_key, 'slow_call_count')) or 0

total_requests = total_requests + 1
failure_count = failure_count + 1

if state == 'half_open' then
    state = 'open'
    redis.call('HMSET', state_key, 'state', state, 'state_change_time', now)
    redis.call('EXPIRE', state_key, 300)
    redis.call('HMSET', counters_key,
        'total_requests', total_requests,
        'failure_count', failure_count,
        'success_count', success_count,
        'slow_call_count', slow_call_count)
    redis.call('EXPIRE', counters_key, 300)
    return {state, total_requests, failure_count, success_count, slow_call_count}
end

if state == 'closed' and total_requests >= min_requests then
    local failure_rate = failure_count / total_requests
    -- 检查失败率熔断
    if failure_rate >= failure_threshold then
        state = 'open'
    end
    -- 检查慢调用率熔断
    if slow_call_rate_threshold > 0 and total_requests > 0 then
        local slow_call_rate = slow_call_count / total_requests
        if slow_call_rate >= slow_call_rate_threshold then
            state = 'open'
        end
    end
end

redis.call('HMSET', state_key, 'state', state, 'state_change_time', now)
redis.call('EXPIRE', state_key, 300)
redis.call('HMSET', counters_key,
    'total_requests', total_requests,
    'failure_count', failure_count,
    'success_count', success_count,
    'slow_call_count', slow_call_count)
redis.call('EXPIRE', counters_key, 300)

return {state, total_requests, failure_count, success_count, slow_call_count}
"""

# 检查是否应尝试重置 Lua 脚本
CB_CHECK_RESET_LUA = """
local state_key = KEYS[1]
local recovery_timeout = tonumber(ARGV[1])
local now = tonumber(ARGV[2])

local state = redis.call('HGET', state_key, 'state') or 'closed'
local state_change_time = tonumber(redis.call('HGET', state_key, 'state_change_time')) or 0

if state == 'open' and (now - state_change_time) >= recovery_timeout then
    state = 'half_open'
    redis.call('HMSET', state_key, 'state', state, 'state_change_time', now)
    redis.call('EXPIRE', state_key, 300)
    -- 重置成功计数器
    local counters_key = KEYS[2]
    redis.call('HSET', counters_key, 'success_count', 0)
    redis.call('EXPIRE', counters_key, 300)
    return {'half_open', 1}
end

return {state, 0}
"""


class CircuitBreaker:
    """熔断器状态机（Redis 分布式状态一致性）"""

    def __init__(self, endpoint: str, config: CircuitBreakerConfig, redis: Optional[aioredis.Redis] = None):
        self.endpoint = endpoint
        self.config = config
        self.redis = redis
        self.lock = asyncio.Lock()

    def _state_key(self) -> str:
        return f"fuse:state:{self.endpoint}"

    def _counters_key(self) -> str:
        return f"fuse:counters:{self.endpoint}"

    async def _init_redis_state(self):
        """初始化 Redis 状态（如果不存在）"""
        if not self.redis:
            return
        exists = await self.redis.exists(self._state_key())
        if not exists:
            now = time.time()
            await self.redis.hset(self._state_key(), mapping={
                "state": "closed",
                "state_change_time": str(now),
            })
            await self.redis.expire(self._state_key(), 300)
            await self.redis.hset(self._counters_key(), mapping={
                "total_requests": "0",
                "failure_count": "0",
                "success_count": "0",
                "slow_call_count": "0",
            })
            await self.redis.expire(self._counters_key(), 300)

    async def record_success(self, duration_ms: float = 0):
        """记录成功请求"""
        if not self.redis:
            return

        await self._init_redis_state()
        now = time.time()

        has_slow_threshold = 1 if self.config.slow_call_threshold is not None else 0
        threshold_val = self.config.slow_call_threshold or 0

        result = await self.redis.eval(
            CB_RECORD_SUCCESS_LUA, 2,
            self._state_key(), self._counters_key(),
            str(self.config.success_threshold), str(now),
            str(int(duration_ms)), str(has_slow_threshold), str(threshold_val)
        )

    async def record_failure(self):
        """记录失败请求"""
        if not self.redis:
            return

        await self._init_redis_state()
        now = time.time()

        slow_rate_threshold = self.config.slow_call_rate_threshold or 0

        result = await self.redis.eval(
            CB_RECORD_FAILURE_LUA, 2,
            self._state_key(), self._counters_key(),
            str(self.config.failure_threshold), str(self.config.min_requests),
            str(now), str(slow_rate_threshold)
        )

    async def should_attempt_reset(self) -> bool:
        """检查是否应该从 OPEN 转为 HALF_OPEN"""
        if not self.redis:
            return False

        now = time.time()
        result = await self.redis.eval(
            CB_CHECK_RESET_LUA, 2,
            self._state_key(), self._counters_key(),
            str(self.config.recovery_timeout), str(now)
        )

        # result[1] == 1 表示已转为 half_open
        return int(result[1]) == 1

    async def get_state(self) -> CircuitState:
        """获取当前状态"""
        if not self.redis:
            return CircuitState.CLOSED
        state_str = await self.redis.hget(self._state_key(), "state")
        if state_str:
            if isinstance(state_str, bytes):
                state_str = state_str.decode()
            try:
                return CircuitState(state_str)
            except ValueError:
                pass
        return CircuitState.CLOSED

    async def call(self, func: Callable, *args, **kwargs):
        """执行被熔断器保护的函数"""
        state = await self.get_state()

        if state == CircuitState.OPEN:
            if not await self.should_attempt_reset():
                raise CircuitBreakerOpenError(f"Circuit breaker is OPEN for {self.endpoint}")

        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            duration_ms = (time.time() - start_time) * 1000
            await self.record_success(duration_ms)
            return result
        except Exception as e:
            await self.record_failure()
            raise

    async def get_stats(self) -> dict:
        """获取熔断器统计信息"""
        if not self.redis:
            return {
                "endpoint": self.endpoint,
                "state": "closed",
                "failure_rate": 0.0,
                "total_requests": 0,
                "failed_requests": 0,
                "slow_call_count": 0,
            }

        state_str = await self.redis.hget(self._state_key(), "state") or "closed"
        if isinstance(state_str, bytes):
            state_str = state_str.decode()

        total_requests = int(await self.redis.hget(self._counters_key(), "total_requests") or 0)
        failure_count = int(await self.redis.hget(self._counters_key(), "failure_count") or 0)
        success_count = int(await self.redis.hget(self._counters_key(), "success_count") or 0)
        slow_call_count = int(await self.redis.hget(self._counters_key(), "slow_call_count") or 0)

        failure_rate = failure_count / total_requests if total_requests > 0 else 0.0

        return {
            "endpoint": self.endpoint,
            "state": state_str,
            "failure_rate": round(failure_rate, 4),
            "total_requests": total_requests,
            "failed_requests": failure_count,
            "success_count": success_count,
            "slow_call_count": slow_call_count,
        }

    async def reset(self):
        """重置熔断器状态（用于配置变更后刷新）"""
        if not self.redis:
            return
        now = time.time()
        await self.redis.hset(self._state_key(), mapping={
            "state": "closed",
            "state_change_time": str(now),
        })
        await self.redis.expire(self._state_key(), 300)
        await self.redis.hset(self._counters_key(), mapping={
            "total_requests": "0",
            "failure_count": "0",
            "success_count": "0",
            "slow_call_count": "0",
        })
        await self.redis.expire(self._counters_key(), 300)


class CircuitBreakerOpenError(Exception):
    pass


class CircuitBreakerManager:
    """熔断器管理器（单例）
    
    P2 #24 修复：所有方法均为公共接口，不再暴露 _breakers 内部字典。
    外部代码应通过本类提供的方法访问熔断器，而非直接操作 _breakers。
    """

    _breakers: Dict[str, CircuitBreaker] = {}
    _lock = asyncio.Lock()

    @classmethod
    async def get_breaker(
        cls, endpoint: str, config: Optional[CircuitBreakerConfig] = None, redis: Optional[aioredis.Redis] = None
    ) -> CircuitBreaker:
        """获取或创建熔断器实例（公共接口）"""
        async with cls._lock:
            if endpoint not in cls._breakers:
                cfg = config or CircuitBreakerConfig()
                cls._breakers[endpoint] = CircuitBreaker(endpoint, cfg, redis)
            return cls._breakers[endpoint]

    @classmethod
    def remove_breaker(cls, endpoint: str) -> bool:
        """移除熔断器实例，返回是否成功移除"""
        return cls._breakers.pop(endpoint, None) is not None

    @classmethod
    def get_all_endpoints(cls) -> List[str]:
        """获取所有已注册的熔断器端点列表（公共接口，替代直接访问 _breakers.keys()）"""
        return list(cls._breakers.keys())

    @classmethod
    async def get_all_stats(cls, redis: Optional[aioredis.Redis] = None) -> List[dict]:
        """获取所有熔断器的统计信息（公共接口，替代 _breakers.items() 遍历）"""
        result = []
        for endpoint in list(cls._breakers.keys()):
            breaker = cls._breakers[endpoint]
            if redis and not breaker.redis:
                breaker.redis = redis
            stats = await breaker.get_stats()
            result.append(stats)
        return result

    @classmethod
    def has_breaker(cls, endpoint: str) -> bool:
        """检查指定端点是否有熔断器实例"""
        return endpoint in cls._breakers

    @classmethod
    def get_breaker_count(cls) -> int:
        """获取已注册熔断器数量"""
        return len(cls._breakers)

    @classmethod
    async def reload_breaker(cls, endpoint: str, config: CircuitBreakerConfig, redis: Optional[aioredis.Redis] = None):
        """重新加载熔断器配置"""
        async with cls._lock:
            if endpoint in cls._breakers:
                old_breaker = cls._breakers[endpoint]
                await old_breaker.reset()
            cls._breakers[endpoint] = CircuitBreaker(endpoint, config, redis)

    @classmethod
    def clear_all(cls):
        """清除所有熔断器实例（用于测试或重置）"""
        cls._breakers.clear()
