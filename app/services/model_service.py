from typing import Optional, List

from app.models.model import Model
from app.repositories.model_repository import ModelRepository


class ModelService:
    def __init__(self, model_repo: ModelRepository):
        self.model_repo = model_repo

    async def get_model(self, model_id: str) -> Model:
        model = await self.model_repo.get_by_id(model_id)
        if not model:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Model not found")
        return model

    async def get_models(self) -> List[Model]:
        return await self.model_repo.get_all_active()

    async def get_all_models(self, skip: int = 0, limit: int = 100) -> List[Model]:
        return await self.model_repo.get_all(skip, limit)
