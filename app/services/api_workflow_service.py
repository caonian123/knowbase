from typing import List
from fastapi import HTTPException

from app.models.api_workflow import ApiWorkflow
from app.schemas.api_workflow import ApiWorkflowCreate, ApiWorkflowUpdate
from app.repositories.api_workflow_repository import ApiWorkflowRepository


class ApiWorkflowService:
    def __init__(self, repo: ApiWorkflowRepository):
        self.repo = repo

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[ApiWorkflow]:
        return await self.repo.get_all(skip, limit)

    async def get_by_id(self, wf_id: int) -> ApiWorkflow:
        wf = await self.repo.get_by_id(wf_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow not found")
        return wf

    async def get_active_by_flow_id(self, flow_id: str) -> ApiWorkflow:
        wf = await self.repo.get_active_by_flow_id(flow_id)
        if not wf:
            raise HTTPException(status_code=404, detail=f"Workflow '{flow_id}' not found or disabled")
        return wf

    async def create(self, data: ApiWorkflowCreate) -> ApiWorkflow:
        existing = await self.repo.get_by_flow_id(data.flow_id)
        if existing:
            raise HTTPException(status_code=400, detail="flow_id already exists")
        wf = ApiWorkflow(**data.model_dump())
        return await self.repo.create(wf)

    async def update(self, wf_id: int, data: ApiWorkflowUpdate) -> ApiWorkflow:
        wf = await self.get_by_id(wf_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(wf, field, value)
        return await self.repo.update(wf)

    async def delete(self, wf_id: int) -> None:
        wf = await self.get_by_id(wf_id)
        await self.repo.delete(wf)
