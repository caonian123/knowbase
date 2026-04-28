from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.model import Model


class ModelRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, model_id: str) -> Optional[Model]:
        result = await self.db.execute(
            select(Model).where(Model.id == model_id)
        )
        return result.scalar_one_or_none()

    async def get_all_active(self) -> List[Model]:
        stmt = (
            select(Model)
            .where(Model.is_active == True)
            .order_by(Model.sort_order.asc(), Model.created_at.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[Model]:
        result = await self.db.execute(
            select(Model).offset(skip).limit(limit).order_by(Model.sort_order, Model.created_at)
        )
        return list(result.scalars().all())
