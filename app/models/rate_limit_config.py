from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float
from sqlalchemy.sql import func
from app.core.database import Base


class RateLimitConfig(Base):
    """限流配置表"""
    __tablename__ = "sys_rate_limit_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    config_key = Column(String(255), unique=True, nullable=False, comment="配置键")
    config_type = Column(String(50), nullable=False, comment="global/endpoint/user/ip")
    qps_limit = Column(Integer, nullable=True)
    tps_limit = Column(Integer, nullable=True)
    concurrency_limit = Column(Integer, nullable=True)
    algorithm = Column(String(50), nullable=True, comment="token_bucket/leaky_bucket/sliding_window")
    burst = Column(Integer, nullable=True)
    window_size = Column(Integer, nullable=True, comment="窗口大小(秒)")
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
