from typing import Optional
from datetime import date, datetime, timezone
from fastapi import APIRouter, Query, HTTPException

from app.core.config import settings
from app.core.elasticsearch import get_es_client

router = APIRouter()


@router.get("/logs/")
async def search_logs(
    keyword: Optional[str] = Query(None, description="关键词搜索（路径/请求体/响应体）"),
    method: Optional[str] = Query(None, description="HTTP 方法: GET, POST, PUT, DELETE"),
    path: Optional[str] = Query(None, description="接口路径，模糊匹配"),
    status_code: Optional[int] = Query(None, description="HTTP 状态码"),
    start_date: Optional[date] = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: Optional[date] = Query(None, description="结束日期 YYYY-MM-DD"),
    client_ip: Optional[str] = Query(None, description="客户端 IP"),
    min_duration: Optional[float] = Query(None, description="最小耗时(ms)"),
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(20, ge=1, le=100, description="每页条数"),
    sort: str = Query("desc", regex="^(asc|desc)$", description="时间排序方向"),
):
    """查询接口访问日志"""
    es = get_es_client()

    # 构建查询条件
    must = []

    if keyword:
        must.append({
            "multi_match": {
                "query": keyword,
                "fields": ["path", "full_url", "request_body", "response_body"],
            }
        })

    if method:
        must.append({"term": {"method": method.upper()}})

    if path:
        must.append({"wildcard": {"path": f"*{path}*"}})

    if status_code:
        must.append({"term": {"status_code": status_code}})

    if client_ip:
        must.append({"term": {"client_ip": client_ip}})

    if min_duration:
        must.append({"range": {"duration_ms": {"gte": min_duration}}})

    # 时间范围
    time_range = {}
    if start_date:
        time_range["gte"] = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc).isoformat()
    if end_date:
        time_range["lte"] = datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc).isoformat()
    if time_range:
        must.append({"range": {"timestamp": time_range}})

    query = {"bool": {"must": must}} if must else {"match_all": {}}

    body = {
        "query": query,
        "sort": [{"timestamp": {"order": sort}}],
        "from": (page - 1) * size,
        "size": size,
    }

    index_pattern = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-*"
    result = await es.search(index=index_pattern, body=body)

    hits = result["hits"]
    return {
        "total": hits["total"]["value"],
        "page": page,
        "size": size,
        "items": [
            {"id": hit["_id"], **hit["_source"]}
            for hit in hits["hits"]
        ],
    }


@router.get("/logs/stats")
async def log_stats(
    start_date: Optional[date] = Query(None, description="开始日期"),
    end_date: Optional[date] = Query(None, description="结束日期"),
):
    """日志统计：请求量、状态码分布、慢接口 Top10"""
    es = get_es_client()

    # 时间范围过滤
    time_filter = []
    time_range = {}
    if start_date:
        time_range["gte"] = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc).isoformat()
    if end_date:
        time_range["lte"] = datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc).isoformat()
    if time_range:
        time_filter.append({"range": {"timestamp": time_range}})

    query = {"bool": {"filter": time_filter}} if time_filter else {"match_all": {}}

    body = {
        "size": 0,
        "query": query,
        "aggs": {
            "status_codes": {
                "terms": {"field": "status_code", "size": 20}
            },
            "methods": {
                "terms": {"field": "method", "size": 10}
            },
            "slow_apis": {
                "terms": {"field": "path", "size": 10, "order": {"avg_duration": "desc"}},
                "aggs": {
                    "avg_duration": {"avg": {"field": "duration_ms"}}
                },
            },
            "avg_duration": {
                "avg": {"field": "duration_ms"}
            },
            "requests_over_time": {
                "date_histogram": {
                    "field": "timestamp",
                    "calendar_interval": "hour",
                },
            },
        },
    }

    index_pattern = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-*"
    result = await es.search(index=index_pattern, body=body)

    aggs = result["aggregations"]
    return {
        "total_requests": result["hits"]["total"]["value"],
        "avg_duration_ms": round(aggs["avg_duration"]["value"] or 0, 2),
        "status_codes": [
            {"code": b["key"], "count": b["doc_count"]}
            for b in aggs["status_codes"]["buckets"]
        ],
        "methods": [
            {"method": b["key"], "count": b["doc_count"]}
            for b in aggs["methods"]["buckets"]
        ],
        "slow_apis_top10": [
            {"path": b["key"], "count": b["doc_count"], "avg_duration_ms": round(b["avg_duration"]["value"], 2)}
            for b in aggs["slow_apis"]["buckets"]
        ],
        "requests_over_time": [
            {"time": b["key_as_string"], "count": b["doc_count"]}
            for b in aggs["requests_over_time"]["buckets"]
        ],
    }


@router.get("/logs/{log_id}")
async def get_log_detail(log_id: str):
    """获取单条日志详情"""
    es = get_es_client()
    index_pattern = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-*"

    result = await es.search(
        index=index_pattern,
        body={"query": {"term": {"_id": log_id}}, "size": 1},
    )

    hits = result["hits"]["hits"]
    if not hits:
        raise HTTPException(status_code=404, detail="Log not found")

    hit = hits[0]
    return {"id": hit["_id"], **hit["_source"]}
