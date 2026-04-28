from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.llm_model import LlmModel


class LlmModelRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, model_id: int) -> Optional[LlmModel]:
        result = await self.db.execute(select(LlmModel).where(LlmModel.id == model_id))
        return result.scalar_one_or_none()

    async def get_all_online(self, model_type: Optional[str] = None) -> List[LlmModel]:
        stmt = select(LlmModel).where(LlmModel.online == True)
        if model_type:
            stmt = stmt.where(LlmModel.model_type == model_type)
        result = await self.db.execute(stmt.order_by(LlmModel.id))
        return list(result.scalars().all())

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[LlmModel]:
        result = await self.db.execute(
            select(LlmModel).offset(skip).limit(limit).order_by(LlmModel.id)
        )
        return list(result.scalars().all())
