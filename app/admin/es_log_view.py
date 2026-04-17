"""
ES 日志查看 - 自定义 Admin 视图
通过 FastAPI 路由实现自定义页面，对接 Elasticsearch 日志
"""
from datetime import datetime, timezone
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse
from starlette.templating import Jinja2Templates
from pathlib import Path

from app.core.config import settings
from app.core.elasticsearch import get_es_client

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


async def es_log_page(request: Request) -> HTMLResponse:
    """ES 日志查看页面"""
    # 认证检查：未登录跳转到 admin 登录页
    if not request.session.get("admin_user_id"):
        return RedirectResponse(url="/admin/login", status_code=302)

    # 获取查询参数
    keyword = request.query_params.get("keyword", "")
    method = request.query_params.get("method", "")
    status_code = request.query_params.get("status_code", "")
    start_date = request.query_params.get("start_date", "")
    end_date = request.query_params.get("end_date", "")
    page = int(request.query_params.get("page", "1"))
    size = 20

    # 构建 ES 查询
    must = []
    if keyword:
        must.append({"multi_match": {"query": keyword, "fields": ["path", "request_body", "response_body"]}})
    if method:
        must.append({"term": {"method": method.upper()}})
    if status_code:
        must.append({"term": {"status_code": int(status_code)}})

    time_range = {}
    if start_date:
        time_range["gte"] = f"{start_date}T00:00:00Z"
    if end_date:
        time_range["lte"] = f"{end_date}T23:59:59Z"
    if time_range:
        must.append({"range": {"timestamp": time_range}})

    query = {"bool": {"must": must}} if must else {"match_all": {}}

    # 查询 ES
    logs = []
    total = 0
    error_msg = ""

    try:
        es = get_es_client()
        index_pattern = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-*"
        result = await es.search(
            index=index_pattern,
            body={
                "query": query,
                "sort": [{"timestamp": {"order": "desc"}}],
                "from": (page - 1) * size,
                "size": size,
            },
        )
        hits = result["hits"]
        total = hits["total"]["value"]
        logs = [{"id": h["_id"], **h["_source"]} for h in hits["hits"]]
    except Exception as e:
        error_msg = str(e)

    total_pages = (total + size - 1) // size

    return _make_template_response(
        request,
        "es_logs.html",
        logs=logs,
        total=total,
        page=page,
        size=size,
        total_pages=total_pages,
        keyword=keyword,
        method=method,
        status_code=status_code,
        start_date=start_date,
        end_date=end_date,
        error_msg=error_msg,
    )


def _make_template_response(request, name, **context):
    """兼容新旧版本 Starlette 的 TemplateResponse"""
    template = templates.get_template(name)
    context["request"] = request
    html = template.render(context)
    return HTMLResponse(html)
