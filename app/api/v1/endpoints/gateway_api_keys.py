"""网关管理接口 - API Key 管理"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.services.api_key_service import APIKeyService
from app.schemas.gateway import APIKeyCreate, APIKeyResponse, APIKeyCreateResponse
from app.schemas.response import success

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


@router.get("/api-keys", response_model=List[APIKeyResponse])
async def list_api_keys(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取当前用户的 API Key 列表"""
    svc = APIKeyService(db)
    keys = await svc.list_by_user(current_user.id, skip=skip, limit=limit)
    return keys


@router.post("/api-keys", response_model=APIKeyCreateResponse)
async def create_api_key(
    data: APIKeyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建 API Key"""
    svc = APIKeyService(db)
    api_key_obj, raw_key = await svc.create(
        user_id=current_user.id,
        name=data.name,
        description=data.description,
        permissions=data.permissions,
        expires_in=data.expires_in,
    )
    return APIKeyCreateResponse(
        id=api_key_obj.id,
        name=api_key_obj.name,
        description=api_key_obj.description,
        permissions=api_key_obj.permissions,
        is_active=api_key_obj.is_active,
        expires_at=api_key_obj.expires_at,
        last_used_at=api_key_obj.last_used_at,
        created_at=api_key_obj.created_at,
        raw_key=raw_key,
    )


@router.delete("/api-keys/{key_id}")
async def revoke_api_key(
    key_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """撤销 API Key"""
    svc = APIKeyService(db)
    revoked = await svc.revoke(key_id)
    if not revoked:
        raise HTTPException(status_code=404, detail="API Key 不存在")
    return success(message="API Key 已撤销")
