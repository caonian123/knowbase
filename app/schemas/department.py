from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class DepartmentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    parent_id: Optional[int] = None
    company_id: int = 0
    sort: int = 0
    leader: str = ""
    status: bool = True


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[int] = None
    sort: Optional[int] = None
    leader: Optional[str] = None
    status: Optional[bool] = None


class DepartmentResponse(BaseModel):
    id: int
    name: str
    parent_id: Optional[int]
    company_id: int
    sort: int
    leader: str
    status: bool
    created_at: datetime

    class Config:
        from_attributes = True


class DepartmentTreeNode(DepartmentResponse):
    children: List["DepartmentTreeNode"] = []
