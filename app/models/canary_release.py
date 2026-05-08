from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.database import Base


class CanaryRelease(Base):
    """灰度发布表"""
    __tablename__ = "sys_canary_releases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    release_id = Column(String(50), unique=True, nullable=False, comment="发布ID")
    service_name = Column(String(100), nullable=False, comment="服务名称")
    config = Column(JSONB, nullable=False, comment="发布配置(stages)")
    status = Column(String(50), nullable=False, default="created", comment="created/active/paused/completed/rolled_back")
    current_stage = Column(Integer, nullable=False, default=0, comment="当前阶段索引")
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(Integer, nullable=True, comment="创建人ID")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
