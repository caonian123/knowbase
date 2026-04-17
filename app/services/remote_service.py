from typing import List
from fastapi import HTTPException

from app.models.remote_url import RemoteUrl
from app.schemas.remote_url import RemoteUrlCreate, RemoteUrlUpdate
from app.repositories.remote_url_repository import RemoteUrlRepository


class RemoteService:
    def __init__(self, repo: RemoteUrlRepository):
        self.repo = repo

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[RemoteUrl]:
        return await self.repo.get_all(skip, limit)

    async def get_by_id(self, remote_id: int) -> RemoteUrl:
        remote = await self.repo.get_by_id(remote_id)
        if not remote:
            raise HTTPException(status_code=404, detail="Remote URL not found")
        return remote

    async def get_active_by_route_key(self, route_key: str) -> RemoteUrl:
        remote = await self.repo.get_by_route_key(route_key)
        if not remote:
            raise HTTPException(status_code=404, detail=f"Route '{route_key}' not found or disabled")
        return remote

    async def create(self, data: RemoteUrlCreate) -> RemoteUrl:
        existing = await self.repo.get_by_route_key(data.route_key)
        if existing:
            raise HTTPException(status_code=400, detail="Route key already exists")
        remote = RemoteUrl(**data.model_dump())
        return await self.repo.create(remote)

    async def update(self, remote_id: int, data: RemoteUrlUpdate) -> RemoteUrl:
        remote = await self.get_by_id(remote_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(remote, field, value)
        return await self.repo.update(remote)

    async def delete(self, remote_id: int) -> None:
        remote = await self.get_by_id(remote_id)
        await self.repo.delete(remote)
