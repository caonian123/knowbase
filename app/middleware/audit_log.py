import json
import time
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings
from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)

# 不记录审计日志的路径
SKIP_PATHS = {
    "/health", "/docs", "/redoc", "/openapi.json",
    f"{settings.API_PREFIX}/openapi.json",
    "/docs/oauth2-redirect",
}

# 不记录的静态资源后缀
SKIP_EXTENSIONS = {
    ".css", ".js", ".ico", ".png", ".jpg", ".jpeg", ".gif",
    ".svg", ".woff", ".woff2", ".ttf", ".map",
}

# 敏感字段脱敏
SENSITIVE_FIELDS = {"password", "token", "authorization", "cookie", "secret"}


def _sanitize_headers(headers: dict) -> dict:
    """脱敏请求头中的敏感字段"""
    sanitized = {}
    for k, v in headers.items():
        if k.lower() in SENSITIVE_FIELDS:
            sanitized[k] = "***REDACTED***"
        else:
            sanitized[k] = v
    return sanitized


def _sanitize_body(body: str, max_length: int = 2000) -> str:
    """脱敏请求体中的敏感字段"""
    if not body:
        return ""
    try:
        data = json.loads(body)
        if isinstance(data, dict):
            for field in SENSITIVE_FIELDS:
                if field in data:
                    data[field] = "***REDACTED***"
            return json.dumps(data, ensure_ascii=False)[:max_length]
    except (json.JSONDecodeError, UnicodeDecodeError):
        pass
    return body[:max_length]


class AuditLogMiddleware(BaseHTTPMiddleware):
    """
    审计日志中间件
    功能：
    1. 生成 request_id 注入请求上下文
    2. 采集请求/响应信息
    3. 异步投递到 Redis Stream，由 audit-worker 消费写入 PG + ES
    """

    # Redis Stream 名称
    STREAM_KEY = "audit:logs_stream"

    async def dispatch(self, request: Request, call_next) -> Response:
        # 中间件开关：关闭时直接放行，但仍然生成 request_id 和 client_ip（下游依赖）
        if not settings.AUDIT_LOG_ENABLED:
            request.state.request_id = str(uuid.uuid4())
            request.state.client_ip = self._get_client_ip(request)
            return await call_next(request)

        path = request.url.path

        # 跳过不需要记录的路径
        if path in SKIP_PATHS:
            request.state.request_id = str(uuid.uuid4())
            request.state.client_ip = self._get_client_ip(request)
            return await call_next(request)

        # 跳过静态资源
        if any(path.endswith(ext) for ext in SKIP_EXTENSIONS):
            request.state.request_id = str(uuid.uuid4())
            request.state.client_ip = self._get_client_ip(request)
            return await call_next(request)

        if "/statics/" in path or "/static/" in path:
            request.state.request_id = str(uuid.uuid4())
            request.state.client_ip = self._get_client_ip(request)
            return await call_next(request)

        # 生成 request_id
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        # 采集客户端IP并注入上下文（下游中间件依赖此字段）
        client_ip = self._get_client_ip(request)
        request.state.client_ip = client_ip

        start_time = time.perf_counter()

        # 采集请求信息
        request_body = ""
        try:
            body_bytes = await request.body()
            request_body = body_bytes.decode("utf-8")[:5000]
            request_body = _sanitize_body(request_body)
        except Exception:
            pass

        # 执行请求
        response = await call_next(request)

        # 计算耗时
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # 判断当前阶段和模块
        phase = "response"
        module = _infer_module(path)

        # 构建审计日志
        log_doc = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id,
            "method": request.method,
            "path": path,
            "full_url": str(request.url),
            "query_params": str(request.query_params),
            "request_body": request_body,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "client_ip": client_ip,
            "user_agent": request.headers.get("user-agent", ""),
            "user_id": getattr(request.state, "user_id", None),
            "username": getattr(request.state, "username", None),
            "auth_type": getattr(request.state, "auth_type", None),
            "request_headers": _sanitize_headers(dict(request.headers)),
            "phase": phase,
            "module": module,
        }

        # 异步投递到 Redis Stream（不阻塞响应）
        try:
            redis = await get_redis()
            await redis.xadd(
                self.STREAM_KEY,
                {k: str(v) if v is not None else "" for k, v in log_doc.items()},
                maxlen=100000,
            )
        except Exception as e:
            logger.warning(f"Failed to deliver audit log to Redis Stream: {e}")

        # Phase 6: Prometheus 指标记录
        try:
            from app.core.metrics import gateway_requests_total, gateway_request_duration_seconds, audit_log_delivered_total
            gateway_requests_total.labels(
                method=request.method,
                path=path,
                status_code=response.status_code,
                module=module,
            ).inc()
            gateway_request_duration_seconds.labels(
                method=request.method,
                path=path,
                module=module,
            ).observe(duration_ms / 1000.0)
            audit_log_delivered_total.labels(module=module).inc()
        except Exception:
            pass  # 指标记录不应影响主流程

        return response

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"


def _infer_module(path: str) -> str:
    """根据请求路径推断所属模块"""
    if "/gateway/auth" in path or "/auth/" in path:
        return "auth"
    elif "/gateway/rate" in path or "/rate" in path:
        return "rate_limit"
    elif "/gateway/circuit" in path or "/circuit" in path:
        return "circuit_breaker"
    elif "/gateway/fallback" in path:
        return "fallback"
    elif "/gateway/routing" in path or "/proxy/" in path:
        return "routing"
    elif "/gateway/" in path:
        return "gateway"
    elif "/admin" in path:
        return "admin"
    else:
        return "api"
