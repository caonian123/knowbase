from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime
from sqlalchemy.sql import func
from app.core.database import Base


class Menu(Base):
    """前端菜单表"""
    __tablename__ = "sys_menus"

    id = Column(Integer, primary_key=True, autoincrement=True)
    menu_key = Column(String(100), unique=True, nullable=False, comment="菜单唯一标识")
    parent_id = Column(Integer, nullable=True, comment="父菜单ID")
    path = Column(String(255), default="", comment="路由路径")
    name = Column(String(100), nullable=False, comment="菜单名称")
    icon = Column(String(100), default="", comment="图标")
    component = Column(String(255), default="", comment="前端组件路径")
    permission = Column(String(100), default="", comment="所需权限标识")
    group = Column("group", String(100), default="", comment="菜单分组", quote=True)
    sort_order = Column(Integer, default=0, comment="排序")
    enabled = Column(Boolean, default=True, comment="是否启用")
    is_visible = Column(Boolean, default=True, comment="是否可见")
    description = Column(Text, default="", comment="描述")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
