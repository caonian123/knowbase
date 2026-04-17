from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Department(Base):
    __tablename__ = "department"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, comment="部门名称")
    parent_id = Column(Integer, ForeignKey("department.id"), nullable=True, comment="上级部门ID")
    company_id = Column(Integer, default=0, comment="所属公司ID")
    sort = Column(Integer, default=0, comment="排序号")
    leader = Column(String(100), default="", comment="部门负责人")
    status = Column(Boolean, default=True, comment="状态: 1启用 0停用")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    parent = relationship("Department", remote_side=[id], backref="children", lazy="selectin")
    contacts = relationship("Contact", back_populates="department", lazy="selectin")

    def __str__(self):
        return self.name
