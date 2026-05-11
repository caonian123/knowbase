from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Organization(Base):
    """组织机构表"""
    __tablename__ = "sys_organizations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="组织名称")
    code = Column(String(100), unique=True, nullable=False, comment="组织编码")
    parent_id = Column(Integer, ForeignKey("sys_organizations.id"), nullable=True, comment="上级组织ID")
    path = Column(String(500), nullable=True, comment="物化路径，如 1.2.5")
    level = Column("level", Integer, nullable=True, comment="层级深度", quote=True)
    description = Column(Text, nullable=True)
    leader = Column(String(100), nullable=True, comment="负责人")
    sort_order = Column(Integer, default=0, comment="排序号")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __str__(self):
        return self.name
