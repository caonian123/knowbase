"""访问日志中间件

P2 #27 修复：明确职责边界
- AuditLogMiddleware: 审计日志 → Redis Stream → audit-worker → PostgreSQL（合规审计、安全分析）
- AccessLogMiddleware: 访问日志 → Elasticsearch（运维监控、接口调试、性能分析）

两者职责不同，但 AccessLog 不再重复生成 request_id，而是复用 AuditLog 注入的 request_id。
AccessLog 不再承担响应包装职责（已由 ResponseWrapperMiddleware 独立处理）。
"""
import asyncio
import json
import time
import logging
from datetime import datetime, timezone

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings
from app.core.elasticsearch import get_es_client

logger = logging.getLogger(__name__)

# 不记录日志的路径
SKIP_PATHS = {
    "/health", "/docs", "/redoc", "/openapi.json",
    f"{settings.API_PREFIX}/openapi.json",
    "/docs/oauth2-redirect",
}

# 不记录日志的静态资源后缀
SKIP_EXTENSIONS = {".css", ".js", ".ico", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".woff", ".woff2", ".ttf", ".map"}


class AccessLogMiddleware(BaseHTTPMiddleware):
    """访问日志中间件 - 将请求/响应信息写入 Elasticsearch
    
    职责：运维监控、接口调试、性能分析
    特点：记录完整的请求/响应体，面向运维人员
    存储：Elasticsearch（支持全文检索、时序分析）
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        # 跳过不需要记录的路径
        if path in SKIP_PATHS:
            return await call_next(request)

        # 跳过静态资源请求
        if any(path.endswith(ext) for ext in SKIP_EXTENSIONS):
            return await call_next(request)

        # 跳过 /admin 下的静态资源
        if "/statics/" in path:
            return await call_next(request)

        start_time = time.perf_counter()

        # 执行请求
        response = await call_next(request)

        # 仅记录 JSON 响应到 ES（其他类型无意义）
        content_type = response.headers.get("content-type", "")
        if "application/json" not in content_type:
            return response

        # 优先从 ResponseWrapper 缓存读取响应体，避免重复消费 body_iterator
        raw_body = getattr(request.state, "_raw_response_body", None)
        if raw_body is not None:
            # ResponseWrapper 已缓存，直接复用
            pass
        else:
            # fallback: 自行读取
            response_chunks = []
            async for chunk in response.body_iterator:
                if isinstance(chunk, bytes):
                    response_chunks.append(chunk)
                else:
                    response_chunks.append(chunk.encode("utf-8"))
            raw_body = b"".join(response_chunks)

            # 原样返回响应（响应包装由 ResponseWrapperMiddleware 处理）
            response = Response(
                content=raw_body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # 复用 AuditLog 注入的 request_id（如不存在则生成）
        request_id = getattr(request.state, "request_id", None)
        if not request_id:
            import uuid
            request_id = str(uuid.uuid4())

        # 解析响应体（截断防止 ES 索引过大）
        response_body = ""
        try:
            response_body = raw_body.decode("utf-8")[:5000]
        except Exception:
            response_body = "<binary>"

        # 获取用户信息（由 Auth 中间件注入）
        user_id = getattr(request.state, "user_id", None)
        username = getattr(request.state, "username", None)

        # 获取客户端 IP
        client_ip = self._get_client_ip(request)

        # 构建访问日志文档（面向运维）
        log_doc = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id,
            "method": request.method,
            "path": path,
            "full_url": str(request.url),
            "query_params": str(request.query_params),
            "status_code": response.status_code,
            "response_body": response_body,
            "duration_ms": duration_ms,
            "client_ip": client_ip,
            "user_agent": request.headers.get("user-agent", ""),
            "user_id": user_id,
            "username": username,
        }

        # 后台异步写入 ES，不阻塞响应返回
        asyncio.create_task(self._write_to_es(log_doc))

        return response

    @staticmethod
    async def _write_to_es(log_doc: dict):
        """后台任务：异步写入 ES"""
        try:
            es = get_es_client()
            index_name = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-{datetime.now(timezone.utc).strftime('%Y.%m.%d')}"
            await es.index(index=index_name, document=log_doc)
        except Exception as e:
            logger.warning(f"Failed to write access log to ES: {e}")

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
