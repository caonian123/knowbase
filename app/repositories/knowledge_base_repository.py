from typing import Optional, List
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_base import KnowledgeBase


class KnowledgeBaseRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, knowledge_id: str) -> Optional[KnowledgeBase]:
        result = await self.db.execute(
            select(KnowledgeBase).where(KnowledgeBase.id == knowledge_id, KnowledgeBase.is_deleted == False)
        )
        return result.scalar_one_or_none()

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[KnowledgeBase]:
        result = await self.db.execute(
            select(KnowledgeBase)
            .where(KnowledgeBase.is_deleted == False)
            .offset(skip).limit(limit)
            .order_by(KnowledgeBase.created_at.desc())
        )
        return list(result.scalars().all())

    async def search(self, keyword: str, skip: int = 0, limit: int = 100) -> List[KnowledgeBase]:
        stmt = (
            select(KnowledgeBase)
            .where(
                KnowledgeBase.is_deleted == False,
                or_(
                    KnowledgeBase.name.ilike(f"%{keyword}%"),
                    KnowledgeBase.description.ilike(f"%{keyword}%"),
                ),
            )
            .offset(skip).limit(limit)
            .order_by(KnowledgeBase.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_created_by(self, user_id: str, skip: int = 0, limit: int = 100) -> List[KnowledgeBase]:
        result = await self.db.execute(
            select(KnowledgeBase)
            .where(KnowledgeBase.created_by == user_id, KnowledgeBase.is_deleted == False)
            .offset(skip).limit(limit)
            .order_by(KnowledgeBase.created_at.desc())
        )
        return list(result.scalars().all())
