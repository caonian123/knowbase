from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.upload_file import UploadFile


class UploadFileRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, file_id: int) -> Optional[UploadFile]:
        result = await self.db.execute(select(UploadFile).where(UploadFile.id == file_id))
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: int, skip: int = 0, limit: int = 100) -> List[UploadFile]:
        result = await self.db.execute(
            select(UploadFile)
            .where(UploadFile.user_id == user_id)
            .offset(skip).limit(limit)
            .order_by(UploadFile.id.desc())
        )
        return list(result.scalars().all())

    async def create(self, upload_file: UploadFile) -> UploadFile:
        self.db.add(upload_file)
        await self.db.flush()
        await self.db.refresh(upload_file)
        return upload_file

    async def delete(self, upload_file: UploadFile) -> None:
        await self.db.delete(upload_file)
        await self.db.flush()
