from sqlalchemy import Column, String, DateTime, Boolean, Text, BigInteger
from sqlalchemy.sql import func
from app.core.database import Base


class File(Base):
    """文件表"""
    __tablename__ = "files"

    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), nullable=False, index=True)
    message_id = Column(String(64), nullable=True, index=True)
    original_name = Column(String(255), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_path = Column(Text, nullable=False)
    file_size = Column(BigInteger, nullable=True, default=0)
    mime_type = Column(String(100), nullable=True, default="application/octet-stream")
    file_type = Column(String(50), nullable=True, default="other")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_deleted = Column(Boolean, nullable=False, default=False)

    def __str__(self):
        return self.original_name
