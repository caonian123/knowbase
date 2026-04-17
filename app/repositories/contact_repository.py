from typing import Optional, List
from sqlalchemy import select, or_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.contact import Contact


class ContactRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_uid(self, uid: int) -> Optional[Contact]:
        result = await self.db.execute(select(Contact).where(Contact.uid == uid))
        return result.scalar_one_or_none()

    async def search(
        self,
        name: str = None,
        no: str = None,
        mobile_no: str = None,
        department_id: int = None,
        is_available: int = None,
        contact_type: str = "person",
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[List[Contact], int]:
        """搜索通讯录，返回 (列表, 总数)"""
        stmt = select(Contact).where(Contact.is_del == 0)

        if contact_type:
            stmt = stmt.where(Contact.staff_type == contact_type)
        if name:
            stmt = stmt.where(Contact.name.like(f"%{name}%"))
        if no:
            stmt = stmt.where(Contact.no.like(f"%{no}%"))
        if mobile_no:
            stmt = stmt.where(Contact.mobile_no.like(f"%{mobile_no}%"))
        if department_id is not None:
            stmt = stmt.where(Contact.department_id == department_id)
        if is_available is not None:
            stmt = stmt.where(Contact.is_available == is_available)

        # 总数
        count_stmt = select(func.count()).select_from(stmt.subquery())
        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar()

        # 分页
        stmt = stmt.order_by(Contact.uid.desc()).offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all()), total

    async def create(self, contact: Contact) -> Contact:
        self.db.add(contact)
        await self.db.flush()
        await self.db.refresh(contact)
        return contact

    async def update(self, contact: Contact) -> Contact:
        await self.db.flush()
        await self.db.refresh(contact)
        return contact

    async def bulk_create(self, contacts: List[Contact]) -> List[Contact]:
        self.db.add_all(contacts)
        await self.db.flush()
        return contacts
