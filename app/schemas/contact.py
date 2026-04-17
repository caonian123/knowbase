from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ContactResponse(BaseModel):
    uid: int
    staff_id: str
    name: str
    staff_type: str
    no: Optional[str]
    position: Optional[str]
    mobile_no: Optional[str]
    email: Optional[str]
    is_available: int
    parent_dept: Optional[str]
    parse_dept: Optional[str]
    department_id: Optional[int]
    login_name: Optional[str]
    memo: Optional[str]
    ctime: Optional[datetime]
    utime: Optional[datetime]

    class Config:
        from_attributes = True


class ContactImportRow(BaseModel):
    """Excel 导入行"""
    name: str
    no: Optional[str] = None
    position: Optional[str] = None
    mobile_no: Optional[str] = None
    email: Optional[str] = None
    department_name: Optional[str] = None
    memo: Optional[str] = None

from pydantic import Field


class ContactCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=30)
    no: Optional[str] = Field(None, max_length=32, description="工号")
    position: Optional[str] = Field(None, max_length=32, description="职务")
    mobile_no: str = Field("", max_length=11, description="手机号")
    email: Optional[str] = Field(None, max_length=50)
    department_id: Optional[int] = Field(None, description="所属部门ID")
    login_name: Optional[str] = None
    memo: Optional[str] = None


class ContactUpdate(BaseModel):
    name: Optional[str] = None
    no: Optional[str] = None
    position: Optional[str] = None
    mobile_no: Optional[str] = None
    email: Optional[str] = None
    department_id: Optional[int] = None
    is_available: Optional[int] = None
    memo: Optional[str] = None
