from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class FileResponse(BaseModel):
    """文件响应"""
    id: str
    user_id: str
    message_id: Optional[str] = None
    original_name: str
    file_name: str
    file_path: str
    file_size: int
    mime_type: str
    file_type: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True
