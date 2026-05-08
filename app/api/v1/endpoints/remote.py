import json
import logging
from typing import List

import httpx
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.repositories.remote_url_repository import RemoteUrlRepository
from app.schemas.remote_url import RemoteUrlCreate, RemoteUrlUpdate, RemoteUrlResponse
from app.services.remote_service import RemoteService

logger = logging.getLogger(__name__)
router = APIRouter()


# ==================== 配置管理 CRUD ====================

@router.get("/remote/config", response_model=List[RemoteUrlResponse])
async def list_remote_urls(
    skip: int = 0, limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    """获取所有远程地址配置"""
    svc = RemoteService(RemoteUrlRepository(db))
    return await svc.get_all(skip, limit)


@router.post("/remote/config", response_model=RemoteUrlResponse, status_code=201)
async def create_remote_url(
    data: RemoteUrlCreate,
    db: AsyncSession = Depends(get_db),
):
    """新增远程地址配置"""
    svc = RemoteService(RemoteUrlRepository(db))
    return await svc.create(data)


@router.put("/remote/config/{remote_id}", response_model=RemoteUrlResponse)
async def update_remote_url(
    remote_id: int,
    data: RemoteUrlUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新远程地址配置"""
    svc = RemoteService(RemoteUrlRepository(db))
    return await svc.update(remote_id, data)


@router.delete("/remote/config/{remote_id}", status_code=204)
async def delete_remote_url(
    remote_id: int,
    db: AsyncSession = Depends(get_db),
):
    """删除远程地址配置"""
    svc = RemoteService(RemoteUrlRepository(db))
    await svc.delete(remote_id)


# ==================== 请求代理转发 ====================

@router.api_route(
    "/remote/proxy/{route_key}",
    methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"],
)
async def proxy_request(
    route_key: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    代理转发请求到第三方地址。
    
    示例：
    - 数据库配置: route_key=openai, target_url=https://api.openai.com/v1/chat/completions
    - 请求: POST /api/v1/remote/proxy/openai
    - 实际转发到: POST https://api.openai.com/v1/chat/completions
    """
    svc = RemoteService(RemoteUrlRepository(db))
    remote = await svc.get_active_by_route_key(route_key)

    # 直接使用 target_url
    forward_url = remote.target_url
    if request.url.query:
        forward_url += f"?{request.url.query}"

    # 构建请求头（透传原始头 + 附加配置头）
    forward_headers = {}
    for key, value in request.headers.items():
        if key.lower() not in ("host", "content-length", "transfer-encoding"):
            forward_headers[key] = value

    # 合并数据库中配置的附加请求头
    if remote.headers:
        try:
            extra_headers = json.loads(remote.headers)
            forward_headers.update(extra_headers)
        except json.JSONDecodeError:
            logger.warning(f"Invalid headers JSON for route '{route_key}'")

    # 读取请求体
    body = await request.body()

    # 发起代理请求
    async with httpx.AsyncClient(timeout=remote.timeout) as client:
        resp = await client.request(
            method=request.method,
            url=forward_url,
            headers=forward_headers,
            content=body,
        )

    # 透传响应头（过滤 hop-by-hop 头）
    skip_headers = {"transfer-encoding", "content-encoding", "content-length", "connection"}
    response_headers = {
        k: v for k, v in resp.headers.items()
        if k.lower() not in skip_headers
    }

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=response_headers,
        media_type=resp.headers.get("content-type"),
    )
