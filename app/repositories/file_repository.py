from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.file import File


class FileRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, file_id: str) -> Optional[File]:
        result = await self.db.execute(
            select(File).where(File.id == file_id, File.is_deleted == False)
        )
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: str, skip: int = 0, limit: int = 100) -> List[File]:
        result = await self.db.execute(
            select(File)
            .where(File.user_id == user_id, File.is_deleted == False)
            .offset(skip).limit(limit)
            .order_by(File.created_at.desc())
        )
        return list(result.scalars().all())

    async def create(self, file: File) -> File:
        self.db.add(file)
        await self.db.flush()
        await self.db.refresh(file)
        return file

    async def soft_delete(self, file_id: str) -> bool:
        file = await self.get_by_id(file_id)
        if not file:
            return False
        file.is_deleted = True
        await self.db.flush()
        return True
