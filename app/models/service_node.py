from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.database import Base


class ServiceNode(Base):
    """服务节点表"""
    __tablename__ = "sys_service_nodes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    node_id = Column(String(50), unique=True, nullable=False, comment="节点ID")
    service_name = Column(String(100), nullable=False, comment="服务名称")
    address = Column(String(500), nullable=False, comment="节点地址")
    weight = Column(Integer, nullable=False, default=1, comment="权重")
    is_healthy = Column(Boolean, nullable=False, default=True, comment="是否健康")
    is_enabled = Column(Boolean, nullable=False, default=True, comment="是否启用")
    health_check_config = Column(JSONB, nullable=True, comment="健康检查配置")
    exclusion_rules = Column(JSONB, nullable=True, comment="剔除规则")
    last_health_check = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
