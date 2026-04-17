from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.repositories.department_repository import DepartmentRepository
from app.schemas.department import DepartmentCreate, DepartmentUpdate, DepartmentResponse
from app.services.department_service import DepartmentService

router = APIRouter()


@router.get("/tree")
async def get_department_tree(db: AsyncSession = Depends(get_db)):
    """获取部门树形结构"""
    svc = DepartmentService(DepartmentRepository(db))
    return await svc.get_tree()


@router.get("/", response_model=List[DepartmentResponse])
async def list_departments(db: AsyncSession = Depends(get_db)):
    """获取所有部门（平铺）"""
    svc = DepartmentService(DepartmentRepository(db))
    return await svc.get_all()


@router.get("/{dept_id}", response_model=DepartmentResponse)
async def get_department(dept_id: int, db: AsyncSession = Depends(get_db)):
    svc = DepartmentService(DepartmentRepository(db))
    return await svc.get_by_id(dept_id)


@router.post("/", response_model=DepartmentResponse, status_code=201)
async def create_department(data: DepartmentCreate, db: AsyncSession = Depends(get_db)):
    svc = DepartmentService(DepartmentRepository(db))
    return await svc.create(data)


@router.put("/{dept_id}", response_model=DepartmentResponse)
async def update_department(dept_id: int, data: DepartmentUpdate, db: AsyncSession = Depends(get_db)):
    svc = DepartmentService(DepartmentRepository(db))
    return await svc.update(dept_id, data)


@router.delete("/{dept_id}", status_code=204)
async def delete_department(dept_id: int, db: AsyncSession = Depends(get_db)):
    svc = DepartmentService(DepartmentRepository(db))
    await svc.delete(dept_id)
