from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float
from sqlalchemy.sql import func
from app.core.database import Base


class CircuitBreakerConfig(Base):
    """熔断器配置表"""
    __tablename__ = "sys_circuit_breaker_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    endpoint = Column(String(255), unique=True, nullable=False, comment="接口路径")
    failure_threshold = Column(Float, nullable=False, default=0.5, comment="失败率阈值")
    recovery_timeout = Column(Integer, nullable=False, default=60, comment="恢复超时(秒)")
    success_threshold = Column(Integer, nullable=False, default=5, comment="半开状态成功阈值")
    min_requests = Column(Integer, nullable=False, default=10, comment="最小请求数才判断")
    slow_call_threshold = Column(Integer, nullable=True, comment="慢调用阈值(ms)")
    slow_call_rate_threshold = Column(Float, nullable=True, comment="慢调用比率阈值")
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
