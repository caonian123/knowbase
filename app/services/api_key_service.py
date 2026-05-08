import secrets
import string
import hashlib
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.core.redis_client import get_redis
from app.models.api_key import APIKey


class APIKeyService:
    """API Key管理服务"""

    PREFIX = "ak"

    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def generate_raw_key(env: str = "live") -> str:
        """生成原始API Key（仅在创建时返回一次）"""
        alphabet = string.ascii_letters + string.digits
        random_part = ''.join(secrets.choice(alphabet) for _ in range(32))
        return f"{APIKeyService.PREFIX}_{env}_{random_part}"

    @staticmethod
    def hash_key(api_key: str) -> str:
        """对API Key进行SHA256哈希"""
        return hashlib.sha256(api_key.encode()).hexdigest()

    async def create(
        self,
        user_id: str,
        name: str,
        description: Optional[str] = None,
        permissions: Optional[list] = None,
        expires_in: Optional[int] = None,
    ) -> tuple[APIKey, str]:
        """
        创建API Key
        返回: (APIKey对象, 原始key值)
        """
        raw_key = self.generate_raw_key()
        key_hash = self.hash_key(raw_key)

        expires_at = None
        if expires_in:
            expires_at = datetime.utcnow() + timedelta(seconds=expires_in)

        api_key = APIKey(
            key_hash=key_hash,
            user_id=user_id,
            name=name,
            description=description,
            permissions=permissions or [],
            expires_at=expires_at,
            is_active=True,
        )
        self.db.add(api_key)
        await self.db.commit()
        await self.db.refresh(api_key)

        # 缓存
        redis = await get_redis()
        await redis.setex(
            f"auth:api_key:{key_hash}",
            300,
            str({"user_id": user_id, "permissions": permissions or []})
        )

        return api_key, raw_key

    async def verify(self, api_key_str: str) -> Optional[dict]:
        """
        验证API Key
        返回: {"user_id": str, "permissions": list} 或 None
        """
        key_hash = self.hash_key(api_key_str)

        # 尝试缓存
        redis = await get_redis()
        cached = await redis.get(f"auth:api_key:{key_hash}")
        if cached:
            import ast
            try:
                return ast.literal_eval(cached)
            except (ValueError, SyntaxError):
                pass

        # 查询数据库
        result = await self.db.execute(
            select(APIKey).where(
                and_(
                    APIKey.key_hash == key_hash,
                    APIKey.is_active == True,
                    (APIKey.expires_at > datetime.utcnow()) | (APIKey.expires_at.is_(None))
                )
            )
        )
        key_obj = result.scalar_one_or_none()
        if not key_obj:
            return None

        # 更新最后使用时间
        key_obj.last_used_at = datetime.utcnow()
        await self.db.commit()

        data = {"user_id": key_obj.user_id, "permissions": key_obj.permissions or []}

        # 写入缓存
        await redis.setex(f"auth:api_key:{key_hash}", 300, str(data))

        return data

    async def revoke(self, key_id: int) -> bool:
        """撤销API Key"""
        result = await self.db.execute(select(APIKey).where(APIKey.id == key_id))
        key_obj = result.scalar_one_or_none()
        if not key_obj:
            return False

        key_obj.is_active = False
        await self.db.commit()

        redis = await get_redis()
        await redis.delete(f"auth:api_key:{key_obj.key_hash}")
        return True

    async def list_by_user(self, user_id: str, skip: int = 0, limit: int = 100):
        """查询用户的API Key列表"""
        result = await self.db.execute(
            select(APIKey)
            .where(APIKey.user_id == user_id, APIKey.is_active == True)
            .offset(skip)
            .limit(limit)
            .order_by(APIKey.created_at.desc())
        )
        return list(result.scalars().all())
