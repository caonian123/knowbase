import asyncio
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
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        request.state.client_ip = self._get_client_ip(request)

        path = request.url.path

        skip_path = (
            path in SKIP_PATHS
            or any(path.endswith(ext) for ext in SKIP_EXTENSIONS)
            or "/statics/" in path
            or "/static/" in path
        )

        if settings.AUDIT_LOG_ENABLED and not skip_path:
            try:
                body_bytes = await request.body()
                request_body = body_bytes.decode("utf-8")[:5000]
                request_body = _sanitize_body(request_body)
            except Exception:
                request_body = ""
        else:
            request_body = ""

        start_time = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        module = _infer_module(path)

        if settings.METRICS_ENABLED and not skip_path:
            try:
                from app.core.metrics import gateway_requests_total, gateway_request_duration_seconds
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
            except Exception:
                pass

        if not settings.AUDIT_LOG_ENABLED or skip_path:
            return response

        client_ip = request.state.client_ip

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
            "phase": "response",
            "module": module,
        }

        # 后台异步投递到 Redis Stream，不阻塞响应返回
        asyncio.create_task(self._deliver_audit_log(log_doc))

        try:
            from app.core.metrics import audit_log_delivered_total
            audit_log_delivered_total.labels(module=module).inc()
        except Exception:
            pass

        return response

    @staticmethod
    async def _deliver_audit_log(log_doc: dict):
        """后台任务：异步投递审计日志到 Redis Stream"""
        try:
            redis = await get_redis()
            await redis.xadd(
                AuditLogMiddleware.STREAM_KEY,
                {k: str(v) if v is not None else "" for k, v in log_doc.items()},
                maxlen=100000,
            )
        except Exception as e:
            logger.warning(f"Failed to deliver audit log to Redis Stream: {e}")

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
