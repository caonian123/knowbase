import ipaddress
from typing import Optional, Tuple

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_
from datetime import datetime

from app.core.redis_client import get_redis
from app.models.ip_whitelist import IPWhitelist
from app.models.ip_blacklist import IPBlacklist


class IPFilterService:
    """IP过滤服务"""

    def __init__(self, db: Optional[AsyncSession] = None):
        self.db = db
        self._redis: Optional[aioredis.Redis] = None

    async def _get_redis(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = await get_redis()
        return self._redis

    async def _load_to_cache(self):
        """将黑白名单加载到Redis缓存"""
        if not self.db:
            return
        redis = await self._get_redis()

        # 加载白名单
        result = await self.db.execute(select(IPWhitelist))
        whitelist = result.scalars().all()
        for item in whitelist:
            if self._is_cidr(item.ip_address):
                await redis.sadd("auth:whitelist:ips:cidr", item.ip_address)
            else:
                await redis.sadd("auth:whitelist:ips:exact", item.ip_address)

        # 加载黑名单
        result = await self.db.execute(select(IPBlacklist))
        blacklist = result.scalars().all()
        for item in blacklist:
            if self._is_cidr(item.ip_address):
                await redis.sadd("auth:blacklist:ips:cidr", item.ip_address)
            else:
                await redis.sadd("auth:blacklist:ips:exact", item.ip_address)

    @staticmethod
    def _is_cidr(ip_str: str) -> bool:
        try:
            ipaddress.ip_network(ip_str, strict=False)
            return "/" in ip_str
        except ValueError:
            return False

    @staticmethod
    def _match_ip(ip_address: str, target: str) -> bool:
        """匹配单个IP或CIDR"""
        try:
            if "/" in target:
                return ipaddress.ip_address(ip_address) in ipaddress.ip_network(target, strict=False)
            return ip_address == target
        except ValueError:
            return False

    async def is_blacklisted(self, ip_address: str) -> Tuple[bool, Optional[str]]:
        """检查IP是否在黑名单中"""
        redis = await self._get_redis()

        # 精确匹配
        if await redis.sismember("auth:blacklist:ips:exact", ip_address):
            return True, "IP is in blacklist (exact)"

        # CIDR匹配
        cidrs = await redis.smembers("auth:blacklist:ips:cidr")
        for cidr in cidrs:
            if self._match_ip(ip_address, cidr):
                return True, f"IP is in blacklist (CIDR: {cidr})"

        # 回退数据库查询
        if self.db:
            result = await self.db.execute(
                select(IPBlacklist).where(
                    and_(
                        or_(IPBlacklist.expires_at > datetime.utcnow(), IPBlacklist.expires_at.is_(None)),
                    )
                )
            )
            items = result.scalars().all()
            for item in items:
                if self._match_ip(ip_address, item.ip_address):
                    return True, f"IP is in blacklist (DB: {item.ip_address})"

        return False, None

    async def is_whitelisted(self, ip_address: str) -> bool:
        """检查IP是否在白名单中"""
        redis = await self._get_redis()

        if await redis.sismember("auth:whitelist:ips:exact", ip_address):
            return True

        cidrs = await redis.smembers("auth:whitelist:ips:cidr")
        for cidr in cidrs:
            if self._match_ip(ip_address, cidr):
                return True

        if self.db:
            result = await self.db.execute(select(IPWhitelist))
            items = result.scalars().all()
            for item in items:
                if self._match_ip(ip_address, item.ip_address):
                    return True

        return False

    async def is_allowed(self, ip_address: str, whitelist_enabled: bool = False) -> Tuple[bool, str]:
        """
        检查IP是否允许访问
        返回: (是否允许, 原因)
        """
        # 1. 黑名单优先检查
        is_black, reason = await self.is_blacklisted(ip_address)
        if is_black:
            return False, reason

        # 2. 如果启用了白名单模式，检查是否在白名单中
        if whitelist_enabled:
            if not await self.is_whitelisted(ip_address):
                return False, "IP is not in whitelist"

        return True, "OK"
