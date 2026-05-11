"""限流与熔断中间件
支持多维度限流 + 熔断器状态检查 + 并发控制 + 降级策略执行 + 运行时统计
"""
import logging

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.redis_client import get_redis
from app.core.rate_limiter import rate_limiter_factory, ConcurrencyRateLimiter
from app.core.circuit_breaker import CircuitBreakerManager, CircuitBreakerConfig, CircuitBreakerOpenError
from app.models.rate_limit_config import RateLimitConfig
from app.models.circuit_breaker_config import CircuitBreakerConfig as CircuitBreakerConfigModel
from app.services.fallback_service import FallbackService
from app.services.stats_service import RateLimitStatsService, CircuitBreakerEventService

logger = logging.getLogger(__name__)


class RateLimitFuseMiddleware(BaseHTTPMiddleware):
    """
    限流与熔断中间件
    支持多维度限流 + 熔断器状态检查 + 并发控制 + 降级策略执行 + 运行时统计
    """

    # 跳过限流的路径
    SKIP_PATHS = {
        "/health", "/docs", "/redoc", "/openapi.json",
        f"{settings.API_PREFIX}/openapi.json",
    }

    async def dispatch(self, request: Request, call_next):
        # 中间件开关：关闭时直接放行
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)

        try:
            return await self._dispatch_inner(request, call_next)
        except Exception as e:
            logger.warning(f"RateLimitFuseMiddleware error, passing through: {e}")
            return await call_next(request)

    async def _dispatch_inner(self, request: Request, call_next):
        path = request.url.path

        # 跳过公开路径
        if any(path.startswith(p) for p in self.SKIP_PATHS):
            return await call_next(request)

        # 获取上下文
        user_id = getattr(request.state, "user_id", None)
        client_ip = getattr(request.state, "client_ip", "unknown")
        endpoint = path

        # 1. 限流检查
        rate_limit_result = await self._check_rate_limit(request, user_id, client_ip, endpoint)

        # 将限流key注入请求上下文，供下游中间件和业务逻辑使用
        rate_limit_key = rate_limit_result.get("rate_limit_key")
        if rate_limit_key:
            request.state.rate_limit_key = rate_limit_key
        if not rate_limit_result["allowed"]:
            # 记录限流统计
            await RateLimitStatsService.record_request(
                endpoint=endpoint, user_id=user_id,
                client_ip=client_ip, allowed=False,
            )
            # Phase 6: Prometheus 限流拒绝指标
            try:
                from app.core.metrics import rate_limit_rejected_total
                rate_limit_rejected_total.labels(
                    endpoint=endpoint,
                    limit_type=rate_limit_result.get("detail", {}).get("type", "unknown"),
                ).inc()
            except Exception:
                pass
            # 尝试执行降级策略
            target_node = getattr(request.state, "target_node", None)
            fallback_response = await self._try_fallback(request, endpoint, "rate_limit_exceeded", target_node)
            if fallback_response:
                return JSONResponse(
                    status_code=fallback_response.get("code", 429),
                    content=fallback_response,
                )

            return JSONResponse(
                status_code=429,
                content={
                    "code": 300001,
                    "message": "Rate limit exceeded",
                    "data": rate_limit_result.get("detail"),
                }
            )

        # 记录限流通过统计
        await RateLimitStatsService.record_request(
            endpoint=endpoint, user_id=user_id,
            client_ip=client_ip, allowed=True,
        )

        # 2. 熔断器检查
        fuse_result = await self._check_circuit_breaker(endpoint)
        if not fuse_result["allowed"]:
            # 记录熔断事件
            breaker = fuse_result.get("breaker")
            breaker_stats = await breaker.get_stats() if breaker else {}
            old_state = breaker_stats.get("state", "unknown")
            await CircuitBreakerEventService.record_event(
                endpoint=endpoint,
                event_type="circuit_open_reject",
                old_state=old_state,
                new_state="open",
                detail=fuse_result.get("detail"),
            )
            # Phase 6: Prometheus 熔断器指标
            try:
                from app.core.metrics import circuit_breaker_state, circuit_breaker_events_total
                state_value = {"closed": 0, "half_open": 1, "open": 2}.get("open", 2)
                circuit_breaker_state.labels(endpoint=endpoint).set(state_value)
                circuit_breaker_events_total.labels(endpoint=endpoint, event_type="circuit_open_reject").inc()
            except Exception:
                pass

            # 尝试执行降级策略
            target_node = getattr(request.state, "target_node", None)
            fallback_response = await self._try_fallback(request, endpoint, "circuit_open", target_node)
            if fallback_response:
                return JSONResponse(
                    status_code=fallback_response.get("code", 503),
                    content=fallback_response,
                )

            return JSONResponse(
                status_code=503,
                content={
                    "code": 300002,
                    "message": "Service temporarily unavailable (circuit breaker open)",
                    "data": fuse_result.get("detail"),
                }
            )

        # 3. 并发限流获取
        concurrency_key = rate_limit_result.get("concurrency_key")
        redis = None
        if concurrency_key:
            redis = await get_redis()
            cl = ConcurrencyRateLimiter()
            ok, current = await cl.acquire(redis, concurrency_key, rate_limit_result.get("concurrency_limit", 100))
            if not ok:
                # 并发限流拒绝
                await RateLimitStatsService.record_request(
                    endpoint=endpoint, user_id=user_id,
                    client_ip=client_ip, allowed=False,
                )
                return JSONResponse(
                    status_code=429,
                    content={
                        "code": 300003,
                        "message": "Concurrency limit exceeded",
                        "data": {"concurrency": current, "limit": rate_limit_result.get("concurrency_limit")},
                    }
                )

        # 4. 执行请求
        try:
            response = await call_next(request)

            # 记录成功用于熔断器统计（计算响应时间用于慢调用检测）
            if fuse_result.get("breaker"):
                duration_ms = 0
                # 尝试从请求状态获取耗时
                if hasattr(request.state, "request_start_time"):
                    import time
                    duration_ms = (time.time() - request.state.request_start_time) * 1000
                await fuse_result["breaker"].record_success(duration_ms)

            return response

        except Exception as e:
            # 记录失败用于熔断器统计
            if fuse_result.get("breaker"):
                await fuse_result["breaker"].record_failure()

                # 检查是否触发熔断
                breaker = fuse_result["breaker"]
                breaker_stats = await breaker.get_stats()
                if breaker_stats.get("state") == "open":
                    await CircuitBreakerEventService.record_event(
                        endpoint=endpoint,
                        event_type="circuit_opened",
                        old_state="closed",
                        new_state="open",
                        detail={"error": str(e)},
                    )
                    # Phase 6: Prometheus 熔断器状态变更指标
                    try:
                        from app.core.metrics import circuit_breaker_state, circuit_breaker_events_total
                        circuit_breaker_state.labels(endpoint=endpoint).set(2)  # open
                        circuit_breaker_events_total.labels(endpoint=endpoint, event_type="circuit_opened").inc()
                    except Exception:
                        pass

            raise

        finally:
            # 释放并发计数（确保异常退出也释放）
            if concurrency_key and redis:
                cl = ConcurrencyRateLimiter()
                await cl.release(redis, concurrency_key)

    async def _check_rate_limit(self, request: Request, user_id, client_ip, endpoint) -> dict:
        """执行限流检查"""
        redis = await get_redis()

        # 加载配置（先查Redis缓存，再查数据库）
        config = await self._get_rate_limit_config(endpoint, user_id, client_ip)
        if not config or not config.get("enabled"):
            return {"allowed": True}

        algorithm = config.get("algorithm", "token_bucket")
        limiter = rate_limiter_factory.get_limiter(algorithm)

        # 构建限流key
        scope = config.get("config_type", "global")
        if scope == "user" and user_id:
            limit_key = f"user:{user_id}"
        elif scope == "ip":
            limit_key = f"ip:{client_ip}"
        elif scope == "endpoint":
            limit_key = f"endpoint:{endpoint}"
        else:
            limit_key = "global"

        # QPS限流
        qps_limit = config.get("qps_limit")
        if qps_limit:
            allowed, detail = await limiter.is_allowed(
                redis,
                limit_key,
                qps_limit,
                burst=config.get("burst"),
                window_size=config.get("window_size", 1)
            )
            if not allowed:
                return {"allowed": False, "detail": detail, "rate_limit_key": limit_key}

        # TPS限流（事务级别，使用独立key）
        tps_limit = config.get("tps_limit")
        if tps_limit:
            tps_limiter = rate_limiter_factory.get_limiter("sliding_window")
            allowed, detail = await tps_limiter.is_allowed(
                redis,
                f"tps:{limit_key}",
                tps_limit,
                window_size=config.get("window_size", 1)
            )
            if not allowed:
                return {"allowed": False, "detail": detail, "rate_limit_key": limit_key}

        # 并发限流（返回key，在主流程中获取和释放）
        concurrency_limit = config.get("concurrency_limit")
        if concurrency_limit:
            return {"allowed": True, "concurrency_key": limit_key, "concurrency_limit": concurrency_limit, "rate_limit_key": limit_key}

        return {"allowed": True, "concurrency_key": None, "rate_limit_key": limit_key}

    async def _get_rate_limit_config(self, endpoint, user_id, client_ip) -> dict | None:
        """按优先级获取限流配置（使用 pipeline 批量查询）"""
        try:
            redis = await get_redis()
        except Exception:
            logger.warning("Redis unavailable in rate limit config, skipping")
            return None

        # 优先级: user > ip > endpoint > global
        keys = []
        if user_id:
            keys.append(f"user:{user_id}")
        keys.append(f"ip:{client_ip}")
        keys.append(f"endpoint:{endpoint}")
        keys.append("global")

        # 批量 Pipeline 查询（1 次网络往返替代 N 次串行 GET）
        pipe = redis.pipeline()
        for key in keys:
            pipe.get(f"rate_limit:config:{key}")
        try:
            results = await pipe.execute()
        except Exception:
            results = [None] * len(keys)

        for key, cached in zip(keys, results):
            if cached:
                try:
                    import json
                    return json.loads(cached)
                except (json.JSONDecodeError, TypeError):
                    pass

        # 回退数据库查询
        try:
            async with AsyncSessionLocal() as db:
                for key in keys:
                    from sqlalchemy import select
                    result = await db.execute(
                        select(RateLimitConfig).where(
                            RateLimitConfig.config_key == key,
                            RateLimitConfig.enabled == True
                        )
                    )
                    cfg = result.scalar_one_or_none()
                    if cfg:
                        data = {
                            "config_key": cfg.config_key,
                            "config_type": cfg.config_type,
                            "qps_limit": cfg.qps_limit,
                            "tps_limit": cfg.tps_limit,
                            "concurrency_limit": cfg.concurrency_limit,
                            "algorithm": cfg.algorithm,
                            "burst": cfg.burst,
                            "window_size": cfg.window_size,
                            "enabled": cfg.enabled,
                        }
                        # 缓存
                        import json
                        try:
                            await redis.setex(
                                f"rate_limit:config:{key}", 300,
                                json.dumps(data, default=str)
                            )
                        except Exception:
                            pass
                        return data
        except Exception as e:
            logger.warning(f"Failed to query rate limit config from DB: {e}")
            return None

        return None

    async def _check_circuit_breaker(self, endpoint) -> dict:
        """检查熔断器状态"""
        try:
            redis = await get_redis()
        except Exception:
            logger.warning("Redis unavailable in circuit breaker check, skipping")
            return {"allowed": True}

        try:
            # 先查 Redis 缓存的熔断器完整配置 JSON
            cb_config_key = f"circuit_breaker:config:{endpoint}"
            cached_config = await redis.get(cb_config_key)

            cfg = None
            if cached_config == "none":
                # 无配置标记，直接放行
                return {"allowed": True}
            elif cached_config and cached_config != "none":
                # 缓存中有完整配置 JSON，直接反序列化（无需再查 DB）
                try:
                    import json as _json
                    cfg_data = _json.loads(cached_config)
                    cfg = type("CircuitBreakerConfigRow", (), cfg_data)()
                except (json.JSONDecodeError, TypeError):
                    cfg = None

            if cfg is None and cached_config != "none":
                # 查询数据库
                try:
                    async with AsyncSessionLocal() as db:
                        from sqlalchemy import select
                        result = await db.execute(
                            select(CircuitBreakerConfigModel).where(
                                CircuitBreakerConfigModel.endpoint == endpoint,
                                CircuitBreakerConfigModel.enabled == True
                            )
                        )
                        cfg = result.scalar_one_or_none()
                except Exception as e:
                    logger.warning(f"Failed to query circuit breaker config from DB: {e}")
                    return {"allowed": True}

                if not cfg:
                    # 无配置，缓存空标记避免反复查库
                    try:
                        await redis.setex(cb_config_key, 60, "none")
                    except Exception:
                        pass
                    return {"allowed": True}

                # 缓存完整配置 JSON（而非仅标记 "1"），后续请求可跳过 DB
                try:
                    import json as _json
                    cfg_data = {
                        "failure_threshold": cfg.failure_threshold,
                        "recovery_timeout": cfg.recovery_timeout,
                        "success_threshold": cfg.success_threshold,
                        "min_requests": cfg.min_requests,
                        "slow_call_threshold": cfg.slow_call_threshold,
                        "slow_call_rate_threshold": cfg.slow_call_rate_threshold,
                    }
                    await redis.setex(cb_config_key, 300, _json.dumps(cfg_data, default=str))
                except Exception:
                    pass
            elif cfg is None and cached_config is None:
                # 首次查询无缓存，查数据库
                try:
                    async with AsyncSessionLocal() as db:
                        from sqlalchemy import select
                        result = await db.execute(
                            select(CircuitBreakerConfigModel).where(
                                CircuitBreakerConfigModel.endpoint == endpoint,
                                CircuitBreakerConfigModel.enabled == True
                            )
                        )
                        cfg = result.scalar_one_or_none()
                except Exception as e:
                    logger.warning(f"Failed to query circuit breaker config from DB: {e}")
                    return {"allowed": True}

                if not cfg:
                    try:
                        await redis.setex(cb_config_key, 60, "none")
                    except Exception:
                        pass
                    return {"allowed": True}

                # 缓存完整配置 JSON
                try:
                    import json as _json
                    cfg_data = {
                        "failure_threshold": cfg.failure_threshold,
                        "recovery_timeout": cfg.recovery_timeout,
                        "success_threshold": cfg.success_threshold,
                        "min_requests": cfg.min_requests,
                        "slow_call_threshold": cfg.slow_call_threshold,
                        "slow_call_rate_threshold": cfg.slow_call_rate_threshold,
                    }
                    await redis.setex(cb_config_key, 300, _json.dumps(cfg_data, default=str))
                except Exception:
                    pass

            config = CircuitBreakerConfig(
                failure_threshold=cfg.failure_threshold,
                recovery_timeout=cfg.recovery_timeout,
                success_threshold=cfg.success_threshold,
                min_requests=cfg.min_requests,
                slow_call_threshold=cfg.slow_call_threshold,
                slow_call_rate_threshold=cfg.slow_call_rate_threshold,
            )

            breaker = await CircuitBreakerManager.get_breaker(endpoint, config, redis)

            # 检查状态
            state = await breaker.get_state()
            if state.value == "open":
                if not await breaker.should_attempt_reset():
                    stats = await breaker.get_stats()
                    return {
                        "allowed": False,
                        "detail": stats,
                        "breaker": breaker,
                    }
                else:
                    # 已转为 half_open
                    try:
                        await CircuitBreakerEventService.record_event(
                            endpoint=endpoint,
                            event_type="state_change",
                            old_state="open",
                            new_state="half_open",
                        )
                    except Exception:
                        pass

            return {"allowed": True, "breaker": breaker}
        except Exception as e:
            logger.warning(f"Circuit breaker check failed, allowing request: {e}")
            return {"allowed": True}

    async def _try_fallback(self, request: Request, endpoint: str, reason: str, target_node: dict = None) -> dict | None:
        """尝试执行降级策略（传入 target_node 支持重试策略）"""
        try:
            async with AsyncSessionLocal() as db:
                fallback_service = FallbackService(db)
                result = await fallback_service.execute_fallback(
                    request, endpoint, reason, target_node=target_node
                )
                return result
        except Exception as e:
            logger.warning(f"Fallback execution error for {endpoint}: {e}")
            return None
