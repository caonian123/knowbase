import time
import uuid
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
    """接口访问日志中间件，将请求/响应信息写入 Elasticsearch"""

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        # 跳过不需要记录的路径
        if path in SKIP_PATHS:
            return await call_next(request)

        # 跳过静态资源请求
        if any(path.endswith(ext) for ext in SKIP_EXTENSIONS):
            return await call_next(request)

        # 跳过 /admin 下的静态资源（statics 目录）
        if "/statics/" in path:
            return await call_next(request)

        request_id = str(uuid.uuid4())
        start_time = time.perf_counter()

        # 读取请求体
        request_body = ""
        try:
            body_bytes = await request.body()
            request_body = body_bytes.decode("utf-8")[:10000]  # 限制大小
        except Exception:
            pass

        # 执行请求
        response = await call_next(request)

        # 读取响应体
        response_body = ""
        response_chunks = []
        async for chunk in response.body_iterator:
            if isinstance(chunk, bytes):
                response_chunks.append(chunk)
            else:
                response_chunks.append(chunk.encode("utf-8"))

        raw_body = b"".join(response_chunks)
        try:
            response_body = raw_body.decode("utf-8")[:10000]
        except Exception:
            response_body = "<binary>"

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # 构建日志文档
        log_doc = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "full_url": str(request.url),
            "query_params": str(request.query_params),
            "request_body": request_body,
            "status_code": response.status_code,
            "response_body": response_body,
            "duration_ms": duration_ms,
            "client_ip": request.client.host if request.client else "",
            "user_agent": request.headers.get("user-agent", ""),
        }

        # 异步写入 ES（不阻塞响应）
        try:
            es = get_es_client()
            index_name = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-{datetime.now(timezone.utc).strftime('%Y.%m.%d')}"
            await es.index(index=index_name, document=log_doc)
        except Exception as e:
            logger.warning(f"Failed to write access log to ES: {e}")

        # 重建响应
        return Response(
            content=raw_body,
            status_code=response.status_code,
            headers=dict(response.headers),
            media_type=response.media_type,
        )
