from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_workflow import ApiWorkflow


class ApiWorkflowRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, wf_id: int) -> Optional[ApiWorkflow]:
        result = await self.db.execute(select(ApiWorkflow).where(ApiWorkflow.id == wf_id))
        return result.scalar_one_or_none()

    async def get_by_flow_id(self, flow_id: str) -> Optional[ApiWorkflow]:
        result = await self.db.execute(select(ApiWorkflow).where(ApiWorkflow.flow_id == flow_id))
        return result.scalar_one_or_none()

    async def get_active_by_flow_id(self, flow_id: str) -> Optional[ApiWorkflow]:
        result = await self.db.execute(
            select(ApiWorkflow).where(ApiWorkflow.flow_id == flow_id, ApiWorkflow.is_active == True)
        )
        return result.scalar_one_or_none()

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[ApiWorkflow]:
        result = await self.db.execute(select(ApiWorkflow).offset(skip).limit(limit))
        return list(result.scalars().all())

    async def create(self, wf: ApiWorkflow) -> ApiWorkflow:
        self.db.add(wf)
        await self.db.flush()
        await self.db.refresh(wf)
        return wf

    async def update(self, wf: ApiWorkflow) -> ApiWorkflow:
        await self.db.flush()
        await self.db.refresh(wf)
        return wf

    async def delete(self, wf: ApiWorkflow) -> None:
        await self.db.delete(wf)
        await self.db.flush()
