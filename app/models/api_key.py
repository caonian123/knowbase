from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean
from sqlalchemy.sql import func
from app.core.database import Base, JSONEncodedList


class APIKey(Base):
    """API Key表"""
    __tablename__ = "sys_api_keys"

    id = Column(Integer, primary_key=True, autoincrement=True)
    key_hash = Column(String(64), unique=True, nullable=False, comment="API Key SHA256哈希")
    user_id = Column(String(64), nullable=False, comment="所属用户ID")
    name = Column(String(100), nullable=True, comment="Key名称")
    description = Column(Text, nullable=True)
    permissions = Column(JSONEncodedList, nullable=True, comment="独立权限列表")
    expires_at = Column(DateTime(timezone=True), nullable=True)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
