from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.core.database import Base


class UploadFile(Base):
    """上传文件记录表"""
    __tablename__ = "upload_file"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    original_name = Column(String(500), nullable=False)
    file_name = Column(String(500), nullable=False)
    file_path = Column(String(1000), nullable=False)
    file_size = Column(Integer, nullable=True, default=0)
    mime_type = Column(String(255), nullable=True, default="application/octet-stream")
    file_type = Column(String(50), nullable=True, default="other")
    create_time = Column(DateTime(timezone=True), server_default=func.now())

    def __str__(self):
        return self.original_name
