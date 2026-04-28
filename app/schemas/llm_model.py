from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class ModelResponse(BaseModel):
    """模型响应"""
    id: str
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None
    max_tokens: Optional[int] = None
    is_active: bool = True
    sort_order: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ModelListResponse(BaseModel):
    """模型列表响应"""
    models: List[ModelResponse]
