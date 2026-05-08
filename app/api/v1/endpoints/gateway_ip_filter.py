"""网关管理接口 - IP 黑白名单管理"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.ip_whitelist import IPWhitelist
from app.models.ip_blacklist import IPBlacklist
from app.schemas.gateway import IPWhitelistCreate, IPWhitelistResponse, IPBlacklistCreate, IPBlacklistResponse
from app.schemas.response import success
from app.core.redis_client import get_redis

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


# ==================== IP 白名单 ====================

@router.get("/ip-whitelist", response_model=List[IPWhitelistResponse])
async def list_whitelist(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取IP白名单列表"""
    result = await db.execute(
        select(IPWhitelist).offset(skip).limit(limit).order_by(IPWhitelist.id.desc())
    )
    return list(result.scalars().all())


@router.post("/ip-whitelist", response_model=IPWhitelistResponse)
async def add_to_whitelist(
    data: IPWhitelistCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """添加IP到白名单"""
    item = IPWhitelist(
        ip_address=data.ip_address,
        description=data.description,
        created_by=current_user.id,
        expires_at=data.expires_at,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)

    # 更新 Redis 缓存
    redis = await get_redis()
    if "/" in data.ip_address:
        await redis.sadd("auth:whitelist:ips:cidr", data.ip_address)
    else:
        await redis.sadd("auth:whitelist:ips:exact", data.ip_address)

    return item


@router.delete("/ip-whitelist/{item_id}")
async def remove_from_whitelist(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """从白名单中移除IP"""
    result = await db.execute(select(IPWhitelist).where(IPWhitelist.id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="白名单记录不存在")

    # 从 Redis 缓存移除
    redis = await get_redis()
    if "/" in item.ip_address:
        await redis.srem("auth:whitelist:ips:cidr", item.ip_address)
    else:
        await redis.srem("auth:whitelist:ips:exact", item.ip_address)

    await db.delete(item)
    await db.commit()
    return success(message="已从白名单移除")


# ==================== IP 黑名单 ====================

@router.get("/ip-blacklist", response_model=List[IPBlacklistResponse])
async def list_blacklist(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取IP黑名单列表"""
    result = await db.execute(
        select(IPBlacklist).offset(skip).limit(limit).order_by(IPBlacklist.id.desc())
    )
    return list(result.scalars().all())


@router.post("/ip-blacklist", response_model=IPBlacklistResponse)
async def add_to_blacklist(
    data: IPBlacklistCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """添加IP到黑名单"""
    item = IPBlacklist(
        ip_address=data.ip_address,
        description=data.description,
        created_by=current_user.id,
        expires_at=data.expires_at,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)

    # 更新 Redis 缓存
    redis = await get_redis()
    if "/" in data.ip_address:
        await redis.sadd("auth:blacklist:ips:cidr", data.ip_address)
    else:
        await redis.sadd("auth:blacklist:ips:exact", data.ip_address)

    return item


@router.delete("/ip-blacklist/{item_id}")
async def remove_from_blacklist(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """从黑名单中移除IP"""
    result = await db.execute(select(IPBlacklist).where(IPBlacklist.id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="黑名单记录不存在")

    # 从 Redis 缓存移除
    redis = await get_redis()
    if "/" in item.ip_address:
        await redis.srem("auth:blacklist:ips:cidr", item.ip_address)
    else:
        await redis.srem("auth:blacklist:ips:exact", item.ip_address)

    await db.delete(item)
    await db.commit()
    return success(message="已从黑名单移除")
