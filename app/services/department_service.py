from typing import List
from fastapi import HTTPException

from app.models.department import Department
from app.schemas.department import DepartmentCreate, DepartmentUpdate, DepartmentTreeNode
from app.repositories.department_repository import DepartmentRepository


class DepartmentService:
    def __init__(self, repo: DepartmentRepository):
        self.repo = repo

    async def get_all(self) -> List[Department]:
        return await self.repo.get_all()

    async def get_by_id(self, dept_id: int) -> Department:
        dept = await self.repo.get_by_id(dept_id)
        if not dept:
            raise HTTPException(status_code=404, detail="Department not found")
        return dept

    async def get_tree(self) -> List[dict]:
        """构建部门树"""
        all_depts = await self.repo.get_all()
        dept_map = {d.id: {
            "id": d.id, "name": d.name, "parent_id": d.parent_id,
            "company_id": d.company_id, "sort": d.sort,
            "leader": d.leader, "status": d.status,
            "created_at": d.created_at, "children": [],
        } for d in all_depts}

        tree = []
        for d in all_depts:
            node = dept_map[d.id]
            if d.parent_id and d.parent_id in dept_map:
                dept_map[d.parent_id]["children"].append(node)
            else:
                tree.append(node)
        return tree

    async def create(self, data: DepartmentCreate) -> Department:
        if data.parent_id:
            parent = await self.repo.get_by_id(data.parent_id)
            if not parent:
                raise HTTPException(status_code=400, detail="Parent department not found")
        dept = Department(**data.model_dump())
        return await self.repo.create(dept)

    async def update(self, dept_id: int, data: DepartmentUpdate) -> Department:
        dept = await self.get_by_id(dept_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(dept, field, value)
        return await self.repo.update(dept)

    async def delete(self, dept_id: int) -> None:
        dept = await self.get_by_id(dept_id)
        children = await self.repo.get_children(dept_id)
        if children:
            raise HTTPException(status_code=400, detail="Cannot delete department with sub-departments")
        await self.repo.delete(dept)
