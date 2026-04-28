from typing import Optional, List
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import Knowledge


class KnowledgeRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, knowledge_id: int) -> Optional[Knowledge]:
        result = await self.db.execute(select(Knowledge).where(Knowledge.id == knowledge_id))
        return result.scalar_one_or_none()

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[Knowledge]:
        result = await self.db.execute(
            select(Knowledge).offset(skip).limit(limit).order_by(Knowledge.id)
        )
        return list(result.scalars().all())

    async def search(self, keyword: str, skip: int = 0, limit: int = 100) -> List[Knowledge]:
        stmt = select(Knowledge).where(
            or_(
                Knowledge.name.ilike(f"%{keyword}%"),
                Knowledge.description.ilike(f"%{keyword}%"),
            )
        ).offset(skip).limit(limit).order_by(Knowledge.id)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_user_id(self, user_id: int, skip: int = 0, limit: int = 100) -> List[Knowledge]:
        result = await self.db.execute(
            select(Knowledge).where(Knowledge.user_id == user_id)
            .offset(skip).limit(limit).order_by(Knowledge.id)
        )
        return list(result.scalars().all())
