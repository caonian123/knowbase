from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.database import Base


class FallbackConfig(Base):
    """降级策略配置表"""
    __tablename__ = "sys_fallback_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    endpoint = Column(String(255), unique=True, nullable=False)
    strategy = Column(String(50), nullable=False, comment="default_response/retry/async_buffer")
    default_response = Column(JSONB, nullable=True)
    retry_times = Column(Integer, nullable=False, default=3)
    retry_interval = Column(Integer, nullable=False, default=1000, comment="毫秒")
    retry_backoff = Column(String(20), nullable=False, default="exponential", comment="fixed/exponential/random")
    retry_max_interval = Column(Integer, nullable=False, default=10000)
    buffer_queue_size = Column(Integer, nullable=False, default=1000)
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
