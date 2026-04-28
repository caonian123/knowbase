from datetime import datetime
from typing import Optional
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.captcha import Captcha


class CaptchaRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, captcha_id: str) -> Optional[Captcha]:
        result = await self.db.execute(
            select(Captcha).where(Captcha.id == captcha_id)
        )
        return result.scalar_one_or_none()

    async def create(self, captcha: Captcha) -> Captcha:
        self.db.add(captcha)
        await self.db.flush()
        await self.db.refresh(captcha)
        return captcha

    async def mark_used(self, captcha_id: str) -> bool:
        captcha = await self.get_by_id(captcha_id)
        if not captcha:
            return False
        captcha.is_used = True
        await self.db.flush()
        return True

    async def cleanup_expired(self) -> int:
        """清理过期和已使用的验证码"""
        stmt = delete(Captcha).where(
            (Captcha.expires_at < datetime.now()) | (Captcha.is_used == True)
        )
        result = await self.db.execute(stmt)
        await self.db.flush()
        return result.rowcount
