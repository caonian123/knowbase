from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.database import Base


class RoutingConfig(Base):
    """路由配置表"""
    __tablename__ = "sys_routing_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    route_id = Column(String(50), unique=True, nullable=False, comment="路由ID")
    name = Column(String(100), nullable=False, comment="路由名称")
    description = Column(Text, nullable=True)
    match_config = Column(JSONB, nullable=False, comment="匹配规则")
    target_config = Column(JSONB, nullable=False, comment="目标配置")
    weight = Column(Integer, nullable=False, default=0, comment="权重")
    priority = Column(Integer, nullable=False, default=0, comment="优先级")
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
