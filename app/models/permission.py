from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.sql import func
from app.core.database import Base


class Permission(Base):
    """权限表"""
    __tablename__ = "sys_permissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False, comment="权限标识，格式 resource:action")
    description = Column(String(255), nullable=True, comment="权限描述")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __str__(self):
        return self.name
