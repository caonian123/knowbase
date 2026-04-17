from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class RemoteUrlCreate(BaseModel):
    route_key: str = Field(..., min_length=1, max_length=100, description="路由标识")
    target_url: str = Field(..., min_length=1, max_length=500, description="目标地址")
    description: str = Field("", max_length=255)
    headers: Optional[str] = Field(None, description="附加请求头，JSON 格式")
    timeout: int = Field(30, ge=1, le=300)
    is_active: bool = True


class RemoteUrlUpdate(BaseModel):
    target_url: Optional[str] = None
    description: Optional[str] = None
    headers: Optional[str] = None
    timeout: Optional[int] = None
    is_active: Optional[bool] = None


class RemoteUrlResponse(BaseModel):
    id: int
    route_key: str
    target_url: str
    description: str
    headers: Optional[str]
    timeout: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True
