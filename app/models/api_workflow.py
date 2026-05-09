from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base
from app.models.biz_role import biz_role_workflow


class ApiWorkflow(Base):
    __tablename__ = "api_workflow"

    id = Column(Integer, primary_key=True, index=True)
    flow_name = Column(String(100), nullable=False, comment="应用名称")
    flow_id = Column(String(100), unique=True, index=True, nullable=False, comment="应用ID")
    flow_desc = Column(String(500), default="", comment="描述")
    bsflow_key = Column(String(200), nullable=False, comment="bisheng的工作流")
    icon = Column(String(500), default="", comment="图标URL")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    biz_roles = relationship("BizRole", secondary=biz_role_workflow, back_populates="workflows", lazy="select")

    def __str__(self):
        return f"{self.flow_name} ({self.flow_id})"
