from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ApiWorkflowCreate(BaseModel):
    flow_name: str = Field(..., min_length=1, max_length=100, description="应用名称")
    flow_id: str = Field(..., min_length=1, max_length=100, description="应用ID")
    flow_desc: str = Field("", max_length=500, description="描述")
    bsflow_key: str = Field(..., min_length=1, max_length=200, description="bisheng工作流")
    icon: str = Field("", max_length=500, description="图标URL")
    is_active: bool = True


class ApiWorkflowUpdate(BaseModel):
    flow_name: Optional[str] = None
    flow_desc: Optional[str] = None
    bsflow_key: Optional[str] = None
    icon: Optional[str] = None
    is_active: Optional[bool] = None


class ApiWorkflowResponse(BaseModel):
    id: int
    flow_name: str
    flow_id: str
    flow_desc: str
    bsflow_key: str
    icon: str
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True
