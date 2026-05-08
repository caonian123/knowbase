from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.database import Base


class ServiceConfig(Base):
    """服务配置表"""
    __tablename__ = "sys_service_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    service_name = Column(String(100), unique=True, nullable=False, comment="服务名称")
    load_balancer_strategy = Column(String(50), nullable=False, default="weighted_round_robin", comment="负载均衡策略")
    failover_config = Column(JSONB, nullable=True, comment="故障转移配置")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
