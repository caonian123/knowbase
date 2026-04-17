from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.remote_url import RemoteUrl


class RemoteUrlRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, remote_id: int) -> Optional[RemoteUrl]:
        result = await self.db.execute(select(RemoteUrl).where(RemoteUrl.id == remote_id))
        return result.scalar_one_or_none()

    async def get_by_route_key(self, route_key: str) -> Optional[RemoteUrl]:
        result = await self.db.execute(
            select(RemoteUrl).where(RemoteUrl.route_key == route_key, RemoteUrl.is_active == True)
        )
        return result.scalar_one_or_none()

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[RemoteUrl]:
        result = await self.db.execute(select(RemoteUrl).offset(skip).limit(limit))
        return list(result.scalars().all())

    async def create(self, remote: RemoteUrl) -> RemoteUrl:
        self.db.add(remote)
        await self.db.flush()
        await self.db.refresh(remote)
        return remote

    async def update(self, remote: RemoteUrl) -> RemoteUrl:
        await self.db.flush()
        await self.db.refresh(remote)
        return remote

    async def delete(self, remote: RemoteUrl) -> None:
        await self.db.delete(remote)
        await self.db.flush()
