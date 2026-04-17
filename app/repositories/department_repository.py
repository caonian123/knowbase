from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.department import Department


class DepartmentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, dept_id: int) -> Optional[Department]:
        result = await self.db.execute(select(Department).where(Department.id == dept_id))
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Optional[Department]:
        result = await self.db.execute(select(Department).where(Department.name == name))
        return result.scalar_one_or_none()

    async def get_all(self) -> List[Department]:
        result = await self.db.execute(select(Department).order_by(Department.sort))
        return list(result.scalars().all())

    async def get_children(self, parent_id: int) -> List[Department]:
        result = await self.db.execute(
            select(Department).where(Department.parent_id == parent_id).order_by(Department.sort)
        )
        return list(result.scalars().all())

    async def create(self, dept: Department) -> Department:
        self.db.add(dept)
        await self.db.flush()
        await self.db.refresh(dept)
        return dept

    async def update(self, dept: Department) -> Department:
        await self.db.flush()
        await self.db.refresh(dept)
        return dept

    async def delete(self, dept: Department) -> None:
        await self.db.delete(dept)
        await self.db.flush()
