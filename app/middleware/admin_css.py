from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


class AdminCSSMiddleware(BaseHTTPMiddleware):
    """在 admin 页面注入自定义 CSS 和 JS"""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        path = request.url.path
        if not path.startswith("/admin"):
            return response
        if "/statics/" in path:
            return response

        content_type = response.headers.get("content-type", "")
        if "text/html" not in content_type:
            return response

        chunks = []
        async for chunk in response.body_iterator:
            if isinstance(chunk, bytes):
                chunks.append(chunk)
            else:
                chunks.append(chunk.encode("utf-8"))

        body = b"".join(chunks)
        html = body.decode("utf-8")

        css_link = '<link rel="stylesheet" href="/static/admin/custom.css">'
        html = html.replace("</head>", f"{css_link}\n</head>", 1)

        js_tag = '<script src="/static/admin/custom.js"></script>'
        html = html.replace("</body>", f"{js_tag}\n</body>", 1)

        new_body = html.encode("utf-8")
        headers = {k: v for k, v in response.headers.items() if k.lower() != "content-length"}

        return Response(
            content=new_body,
            status_code=response.status_code,
            headers=headers,
            media_type="text/html",
        )
