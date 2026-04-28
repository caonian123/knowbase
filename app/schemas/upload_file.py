from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class UploadFileResponse(BaseModel):
    """上传文件响应"""
    id: int
    original_name: str
    file_name: str
    file_path: str
    file_size: int
    mime_type: str
    file_type: str
    create_time: Optional[datetime] = None

    class Config:
        from_attributes = True
