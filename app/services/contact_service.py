import uuid
from typing import List
from datetime import datetime
from fastapi import HTTPException

from app.models.contact import Contact
from app.schemas.contact import ContactCreate, ContactUpdate, ContactImportRow
from app.repositories.contact_repository import ContactRepository
from app.repositories.department_repository import DepartmentRepository


class ContactService:
    def __init__(self, contact_repo: ContactRepository, dept_repo: DepartmentRepository = None):
        self.contact_repo = contact_repo
        self.dept_repo = dept_repo

    async def search(self, **kwargs) -> tuple[List[Contact], int]:
        return await self.contact_repo.search(**kwargs)

    async def get_by_uid(self, uid: int) -> Contact:
        contact = await self.contact_repo.get_by_uid(uid)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")
        return contact

    async def create(self, data: ContactCreate) -> Contact:
        contact = Contact(
            staff_id=uuid.uuid4().hex,
            lunid=uuid.uuid4().hex,
            name=data.name,
            staff_type="person",
            no=data.no,
            position=data.position,
            mobile_no=data.mobile_no or "",
            email=data.email,
            department_id=data.department_id,
            login_name=data.login_name,
            memo=data.memo,
            is_available=1,
            is_del=0,
            ctime=datetime.now(),
            utime=datetime.now(),
        )
        return await self.contact_repo.create(contact)

    async def update(self, uid: int, data: ContactUpdate) -> Contact:
        contact = await self.get_by_uid(uid)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(contact, field, value)
        contact.utime = datetime.now()
        return await self.contact_repo.update(contact)

    async def disable(self, uid: int) -> Contact:
        contact = await self.get_by_uid(uid)
        contact.is_available = 0
        contact.utime = datetime.now()
        return await self.contact_repo.update(contact)

    async def soft_delete(self, uid: int) -> None:
        contact = await self.get_by_uid(uid)
        contact.is_del = 1
        contact.utime = datetime.now()
        await self.contact_repo.update(contact)

    async def bulk_import(self, rows: List[ContactImportRow]) -> int:
        """批量导入，返回导入数量"""
        contacts = []
        for row in rows:
            dept_id = None
            if row.department_name and self.dept_repo:
                dept = await self.dept_repo.get_by_name(row.department_name)
                if dept:
                    dept_id = dept.id

            contacts.append(Contact(
                staff_id=uuid.uuid4().hex,
                lunid=uuid.uuid4().hex,
                name=row.name,
                staff_type="person",
                no=row.no,
                position=row.position,
                mobile_no=row.mobile_no or "",
                email=row.email,
                department_id=dept_id,
                memo=row.memo,
                is_available=1,
                is_del=0,
                ctime=datetime.now(),
                utime=datetime.now(),
            ))

        await self.contact_repo.bulk_create(contacts)
        return len(contacts)
