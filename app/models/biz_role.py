from sqlalchemy import Column, Integer, String, Boolean, DateTime, Table, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base

# 业务用户-角色 多对多
biz_user_role = Table(
    "biz_user_role",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("account.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", Integer, ForeignKey("biz_role.id", ondelete="CASCADE"), primary_key=True),
)

# 业务角色-智能体 多对多
biz_role_workflow = Table(
    "biz_role_workflow",
    Base.metadata,
    Column("role_id", Integer, ForeignKey("biz_role.id", ondelete="CASCADE"), primary_key=True),
    Column("workflow_id", Integer, ForeignKey("api_workflow.id", ondelete="CASCADE"), primary_key=True),
)


class BizRole(Base):
    __tablename__ = "biz_role"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, comment="角色名称")
    code = Column(String(100), unique=True, nullable=False, comment="角色编码")
    description = Column(String(255), default="", comment="描述")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    users = relationship("User", secondary=biz_user_role, back_populates="biz_roles", lazy="selectin")
    workflows = relationship("ApiWorkflow", secondary=biz_role_workflow, back_populates="biz_roles", lazy="selectin")

    def __str__(self):
        return self.name
