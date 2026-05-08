from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.sql import func
from app.core.database import Base


class IPBlacklist(Base):
    """IP黑名单表"""
    __tablename__ = "sys_ip_blacklist"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ip_address = Column(String(50), nullable=False, comment="IP地址或CIDR")
    description = Column(String(255), nullable=True)
    created_by = Column(String(64), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
