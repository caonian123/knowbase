import json
import logging
from datetime import datetime, timezone

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, StreamingResponse

logger = logging.getLogger(__name__)

# 不需要包装的路径前缀（admin 后台、health 检查、docs 等）
SKIP_PATH_PREFIXES = ("/admin", "/health", "/docs", "/redoc", "/openapi.json", "/static")

# 不需要包装的 content-type
SKIP_CONTENT_TYPES = (
    "text/event-stream",       # SSE 流式响应
    "application/octet-stream", # 二进制流
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",  # Excel 下载
    "image/",                   # 图片
)


def should_skip_wrapper(path: str, content_type: str) -> bool:
    """判断是否需要跳过响应包装"""
    # 跳过不需要包装的路径
    if any(path.startswith(prefix) for prefix in SKIP_PATH_PREFIXES):
        return True

    # 跳过特殊 content-type
    if any(ct in content_type for ct in SKIP_CONTENT_TYPES):
        return True

    return False


def wrap_response_body(raw_body: bytes, request: Request) -> tuple[bytes, bool]:
    """
    包装响应体为统一格式（含 request_id + timestamp）。
    返回 (wrapped_body, is_wrapped)
    """
    if not raw_body:
        return raw_body, False

    try:
        original_data = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return raw_body, False

    # 检查是否已经是统一格式（避免重复包装）
    if (
        isinstance(original_data, dict)
        and "code" in original_data
        and "message" in original_data
        and "data" in original_data
    ):
        # 已有统一格式，补全 request_id 和 timestamp（如缺失）
        if "request_id" not in original_data:
            original_data["request_id"] = getattr(request.state, "request_id", "")
        if "timestamp" not in original_data:
            original_data["timestamp"] = datetime.now(timezone.utc).isoformat()
        wrapped_body = json.dumps(original_data, ensure_ascii=False, default=str).encode("utf-8")
        return wrapped_body, True

    # 包装为统一格式
    wrapped = {
        "code": 0,
        "message": "success",
        "data": original_data,
        "request_id": getattr(request.state, "request_id", ""),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    wrapped_body = json.dumps(wrapped, ensure_ascii=False, default=str).encode("utf-8")
    return wrapped_body, True


class ResponseWrapperMiddleware(BaseHTTPMiddleware):
    """
    统一响应包装中间件。
    将 JSON 响应自动包装为 {"code": 0, "message": "success", "data": ..., "request_id": ..., "timestamp": ...} 格式。
    排除 StreamingResponse、非 JSON 响应、204 无返回体、admin/health 等路径。
    对于已经是 {code, message, data} 格式的响应补全 request_id 和 timestamp。
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        path = request.url.path
        content_type = response.headers.get("content-type", "")

        # 跳过不需要包装的路径和内容类型
        if should_skip_wrapper(path, content_type):
            return response

        # 跳过 StreamingResponse
        if isinstance(response, StreamingResponse):
            return response

        # 跳过 204 无返回体
        if response.status_code == 204:
            return response

        # 跳过非 JSON 响应
        if "application/json" not in content_type:
            return response

        # 读取响应体
        response_chunks = []
        async for chunk in response.body_iterator:
            if isinstance(chunk, bytes):
                response_chunks.append(chunk)
            else:
                response_chunks.append(chunk.encode("utf-8"))

        raw_body = b"".join(response_chunks)

        # 缓存响应体到 request.state，供下游中间件（如 AccessLog）复用，避免重复读取
        request.state._raw_response_body = raw_body

        # 包装响应体
        wrapped_body, is_wrapped = wrap_response_body(raw_body, request)

        # 更新 headers
        headers = dict(response.headers)
        headers["content-length"] = str(len(wrapped_body))

        return Response(
            content=wrapped_body,
            status_code=response.status_code,
            headers=headers,
            media_type="application/json",
        )
