"""动态路由中间件
请求转发、响应包装、故障转移
"""
import asyncio
import json
import logging
import time

import aiohttp
from fastapi import Request
from fastapi.responses import Response, JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.route_matcher import route_matcher
from app.core.load_balancer import load_balancer_factory
from app.core.redis_client import get_redis
from app.core.database import AsyncSessionLocal
from app.models.service_config import ServiceConfig
from app.services.service_discovery import ServiceDiscovery
from app.services.canary_service import CanaryService
from app.services.fallback_service import FallbackService
from app.models.routing_log import RoutingLog

from sqlalchemy import select

logger = logging.getLogger(__name__)

# 模块级共享 aiohttp ClientSession（复用 TCP 连接）
_proxy_session: aiohttp.ClientSession | None = None


async def _get_proxy_session() -> aiohttp.ClientSession:
    """获取共享的代理请求 Session"""
    global _proxy_session
    if _proxy_session is None or _proxy_session.closed:
        timeout = aiohttp.ClientTimeout(total=30)
        _proxy_session = aiohttp.ClientSession(timeout=timeout)
    return _proxy_session


async def close_proxy_session():
    """关闭共享 Session（在应用关闭时调用）"""
    global _proxy_session
    if _proxy_session and not _proxy_session.closed:
        await _proxy_session.close()
    _proxy_session = None


class DynamicRoutingMiddleware(BaseHTTPMiddleware):
    """动态路由中间件

    执行顺序: AuditLog → Auth → RateLimitFuse → DynamicRouting
    仅对 /api/v1/proxy/ 前缀的请求执行路由转发，其他直接放行
    """

    PROXY_PREFIX = "/api/v1/proxy/"
    # 用于防止循环转发的内部标记 Header
    _LOOP_PREVENTION_HEADER = "X-Proxy-Forwarded-By"

    async def dispatch(self, request: Request, call_next):
        # 中间件开关：关闭时直接放行
        if not settings.ROUTING_ENABLED:
            return await call_next(request)

        path = request.url.path

        # 非代理请求直接放行
        if not path.startswith(self.PROXY_PREFIX):
            return await call_next(request)

        # 防止循环转发：检查是否已被本中间件转发过
        if request.headers.get(self._LOOP_PREVENTION_HEADER) == "dynamic-routing":
            logger.warning(f"Loop detected for {path}, skipping proxy")
            return await call_next(request)

        start_time = time.time()
        request_id = getattr(request.state, "request_id", "")

        try:
            # 1. 解析请求信息
            req_info = {
                "path": path,
                "method": request.method,
                "headers": dict(request.headers),
                "query": str(request.query_params),
            }

            # 2. 路由匹配
            route = await route_matcher.match(path, req_info["headers"])
            if not route:
                return JSONResponse(
                    status_code=404,
                    content={
                        "code": 400001,
                        "message": "No matching route found",
                        "data": {"path": path},
                    },
                )

            request.state.route_config = route

            # 3. 路径改写（target_config.path_rewrite）
            #    例: {"path_rewrite": {"strip_prefix": "/api/v1/proxy", "add_prefix": "/api/v1"}}
            target_config = route.get("target_config", {})
            rewrite_rules = target_config.get("path_rewrite", {})
            forward_path = path
            if rewrite_rules:
                strip_prefix = rewrite_rules.get("strip_prefix", "")
                add_prefix = rewrite_rules.get("add_prefix", "")
                if strip_prefix and forward_path.startswith(strip_prefix):
                    forward_path = forward_path[len(strip_prefix):]
                if add_prefix:
                    forward_path = add_prefix + forward_path
            # 保存改写后的路径供转发使用
            request.state.forward_path = forward_path

            # 4. 获取目标服务可用节点
            service_name = target_config.get("service", "")
            nodes = await ServiceDiscovery.get_healthy_nodes(service_name)

            # 为节点附加 Redis 中的实际连接数（Pipeline 批量查询，1 次网络往返）
            redis = await get_redis()
            if nodes:
                pipe = redis.pipeline()
                for node in nodes:
                    conn_key = f"service:{service_name}:connections:{node.get('node_id', '')}"
                    pipe.get(conn_key)
                conn_counts = await pipe.execute()
                for node, count in zip(nodes, conn_counts):
                    node["active_connections"] = int(count) if count else 0

            if not nodes:
                # 无可用节点，尝试降级
                fallback_response = await self._try_fallback(request, service_name, "no_healthy_nodes")
                if fallback_response:
                    return JSONResponse(
                        status_code=fallback_response.get("code", 503),
                        content=fallback_response,
                    )
                return JSONResponse(
                    status_code=503,
                    content={
                        "code": 400002,
                        "message": f"No healthy nodes available for service: {service_name}",
                        "data": None,
                    },
                )

            # 5. 灰度发布规则应用（优先查 Redis 缓存）
            canary_cache_key = f"canary:config:{service_name}"
            canary_config = None
            try:
                cached_canary = await redis.get(canary_cache_key)
                if cached_canary and cached_canary != "none":
                    canary_config = json.loads(cached_canary)
                elif cached_canary == "none":
                    canary_config = None
                else:
                    async with AsyncSessionLocal() as db:
                        canary_service = CanaryService(db)
                        canary_config = await canary_service.get_active_release(service_name)
                    try:
                        if canary_config:
                            await redis.setex(canary_cache_key, 60, json.dumps(canary_config, default=str))
                        else:
                            await redis.setex(canary_cache_key, 60, "none")
                    except Exception:
                        pass
            except Exception:
                # 缓存异常时回退 DB 查询
                async with AsyncSessionLocal() as db:
                    canary_service = CanaryService(db)
                    canary_config = await canary_service.get_active_release(service_name)

            if canary_config:
                async with AsyncSessionLocal() as db:
                    canary_service = CanaryService(db)
                    nodes = await canary_service.apply_canary_weights(nodes, canary_config, request)

            # 6. 负载均衡选择节点
            lb_strategy = target_config.get("load_balancer", "weighted_round_robin")
            # 也查服务配置表
            lb_strategy, failover_config = await self._get_service_config(service_name, lb_strategy)
            lb = load_balancer_factory.get_balancer(lb_strategy)
            target_node = lb.select(nodes, request)

            if not target_node:
                return JSONResponse(
                    status_code=503,
                    content={"code": 400002, "message": "Failed to select target node", "data": None},
                )

            request.state.target_node = target_node

            # 7. 递增连接计数（LeastConnections 支持）
            node_id = target_node.get("node_id", "")
            conn_key = f"service:{service_name}:connections:{node_id}"
            await redis.incr(conn_key)
            await redis.expire(conn_key, 300)

            try:
                upstream_response = await self._forward_request(request, target_node)
                response_time = int((time.time() - start_time) * 1000)

                # 记录路由日志（异步，不阻塞响应）
                await self._record_routing_log(
                    request_id=request_id,
                    service_name=service_name,
                    route_id=route.get("route_id", ""),
                    node_id=node_id,
                    client_ip=getattr(request.state, "client_ip", ""),
                    request_path=path,
                    request_method=request.method,
                    response_status=upstream_response["status_code"],
                    response_time=response_time,
                    is_success=upstream_response["status_code"] < 500,
                )

                # Phase 6: Prometheus 路由延迟指标
                try:
                    from app.core.metrics import routing_upstream_latency, routing_requests_total
                    routing_upstream_latency.labels(
                        service_name=service_name,
                        node_id=node_id,
                        route_id=route.get("route_id", ""),
                    ).observe(response_time / 1000.0)
                    routing_requests_total.labels(
                        service_name=service_name,
                        status="success" if upstream_response["status_code"] < 500 else "error",
                    ).inc()
                except Exception:
                    pass

                return Response(
                    content=upstream_response["body"],
                    status_code=upstream_response["status_code"],
                    headers={
                        k: v for k, v in upstream_response["headers"].items()
                        if k.lower() not in ["content-encoding", "transfer-encoding", "content-length"]
                    },
                )

            except Exception as e:
                response_time = int((time.time() - start_time) * 1000)
                logger.error(f"Forward request failed for {path}: {e}")

                # 读取故障转移配置
                max_retries = 2
                retry_timeout = 30
                if failover_config:
                    max_retries = failover_config.get("max_retries", 2)
                    retry_timeout = failover_config.get("timeout", 30)

                # 故障转移: 重试其他节点
                other_nodes = [n for n in nodes if n.get("node_id") != node_id]
                if other_nodes:
                    for retry_node in other_nodes[:max_retries]:
                        retry_node_id = retry_node.get("node_id", "")
                        retry_conn_key = f"service:{service_name}:connections:{retry_node_id}"
                        try:
                            # 递增重试节点连接计数
                            await redis.incr(retry_conn_key)
                            await redis.expire(retry_conn_key, 300)

                            upstream_response = await self._forward_request(request, retry_node)
                            response_time = int((time.time() - start_time) * 1000)

                            await self._record_routing_log(
                                request_id=request_id,
                                service_name=service_name,
                                route_id=route.get("route_id", ""),
                                node_id=retry_node_id,
                                client_ip=getattr(request.state, "client_ip", ""),
                                request_path=path,
                                request_method=request.method,
                                response_status=upstream_response["status_code"],
                                response_time=response_time,
                                is_success=upstream_response["status_code"] < 500,
                            )

                            return Response(
                                content=upstream_response["body"],
                                status_code=upstream_response["status_code"],
                                headers={
                                    k: v for k, v in upstream_response["headers"].items()
                                    if k.lower() not in ["content-encoding", "transfer-encoding", "content-length"]
                                },
                            )
                        except Exception as retry_err:
                            logger.warning(f"Retry failed on node {retry_node_id}: {retry_err}")
                            continue
                        finally:
                            # 释放重试节点连接计数
                            current = await redis.get(retry_conn_key)
                            if current and int(current) > 0:
                                await redis.decr(retry_conn_key)

                # 所有重试失败，尝试降级
                fallback_response = await self._try_fallback(request, service_name, "all_nodes_failed")
                if fallback_response:
                    return JSONResponse(
                        status_code=fallback_response.get("code", 503),
                        content=fallback_response,
                    )

                return JSONResponse(
                    status_code=503,
                    content={"code": 400003, "message": "Service unavailable after failover", "data": {"error": str(e)}},
                )

            finally:
                # 释放主节点连接计数
                current = await redis.get(conn_key)
                if current and int(current) > 0:
                    await redis.decr(conn_key)

        except Exception as e:
            logger.exception(f"Dynamic routing middleware error: {e}")
            return await call_next(request)

    async def _forward_request(self, request: Request, node: dict) -> dict:
        """转发请求到上游节点（复用共享 Session）"""
        # 使用路径改写后的路径（如有），否则使用原始路径
        forward_path = getattr(request.state, "forward_path", None) or request.url.path
        target_url = f"{node['address']}{forward_path}"

        body = await request.body()

        # 构建转发 Header：排除 hop-by-hop 头，添加循环防护头
        forward_headers = {
            k: v for k, v in request.headers.items()
            if k.lower() not in ["host", "content-length"]
        }
        forward_headers[self._LOOP_PREVENTION_HEADER] = "dynamic-routing"

        session = await _get_proxy_session()
        async with session.request(
            method=request.method,
            url=target_url,
            headers=forward_headers,
            params=request.query_params,
            data=body,
        ) as resp:
            return {
                "status_code": resp.status,
                "body": await resp.read(),
                "headers": dict(resp.headers),
            }

    async def _try_fallback(self, request: Request, endpoint: str, reason: str) -> dict | None:
        """尝试执行降级策略"""
        try:
            async with AsyncSessionLocal() as db:
                fallback_service = FallbackService(db)
                target_node = getattr(request.state, "target_node", None)
                return await fallback_service.execute_fallback(
                    request, endpoint, reason, target_node=target_node
                )
        except Exception as e:
            logger.error(f"Fallback error for {endpoint}: {e}")
            return None

    async def _get_service_config(self, service_name: str, default_lb: str) -> tuple[str, dict | None]:
        """获取服务的负载均衡策略和故障转移配置（优先查 Redis 缓存）"""
        try:
            redis = await get_redis()
            svc_config_key = f"service:config:{service_name}"
            cached = await redis.get(svc_config_key)
            if cached and cached != "none":
                try:
                    data = json.loads(cached)
                    return data.get("lb_strategy", default_lb), data.get("failover")
                except (json.JSONDecodeError, TypeError):
                    pass
            elif cached == "none":
                return default_lb, None
        except Exception:
            pass

        try:
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(ServiceConfig).where(ServiceConfig.service_name == service_name)
                )
                config = result.scalar_one_or_none()
                if config:
                    failover = config.failover_config
                    if isinstance(failover, str):
                        try:
                            failover = json.loads(failover)
                        except (json.JSONDecodeError, TypeError):
                            failover = None
                    # 缓存到 Redis
                    try:
                        redis = await get_redis()
                        cache_data = {
                            "lb_strategy": config.load_balancer_strategy,
                            "failover": failover,
                        }
                        await redis.setex(svc_config_key, 300, json.dumps(cache_data, default=str))
                    except Exception:
                        pass
                    return config.load_balancer_strategy, failover
                else:
                    # 无配置，缓存空标记
                    try:
                        redis = await get_redis()
                        await redis.setex(svc_config_key, 60, "none")
                    except Exception:
                        pass
        except Exception:
            pass
        return default_lb, None

    async def _record_routing_log(self, **kwargs):
        """记录路由日志（后台异步写入，不阻塞响应）"""
        asyncio.create_task(self._write_routing_log(**kwargs))

    @staticmethod
    async def _write_routing_log(**kwargs):
        """后台任务：写入路由日志到数据库"""
        try:
            async with AsyncSessionLocal() as db:
                log = RoutingLog(**kwargs)
                db.add(log)
                await db.commit()
        except Exception as e:
            logger.debug(f"Failed to record routing log: {e}")
