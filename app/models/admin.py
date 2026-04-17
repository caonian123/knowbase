from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Table
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base

# 角色-权限 多对多关联表
role_permission = Table(
    "role_permission",
    Base.metadata,
    Column("role_id", Integer, ForeignKey("admin_role.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", Integer, ForeignKey("admin_permission.id", ondelete="CASCADE"), primary_key=True),
)

# 用户-角色 多对多关联表
admin_user_role = Table(
    "admin_user_role",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("admin_user.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", Integer, ForeignKey("admin_role.id", ondelete="CASCADE"), primary_key=True),
)

# 角色-菜单 多对多关联表
role_menu = Table(
    "role_menu",
    Base.metadata,
    Column("role_id", Integer, ForeignKey("admin_role.id", ondelete="CASCADE"), primary_key=True),
    Column("menu_id", Integer, ForeignKey("admin_menu.id", ondelete="CASCADE"), primary_key=True),
)


class AdminUser(Base):
    __tablename__ = "admin_user"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    email = Column(String(255), default="")
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    avatar = Column(String(500), default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    roles = relationship("AdminRole", secondary=admin_user_role, back_populates="users", lazy="selectin")

    def __str__(self):
        return self.username


class AdminRole(Base):
    __tablename__ = "admin_role"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, comment="角色名称")
    code = Column(String(100), unique=True, nullable=False, comment="角色编码")
    description = Column(String(255), default="")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    users = relationship("AdminUser", secondary=admin_user_role, back_populates="roles", lazy="selectin")
    permissions = relationship("AdminPermission", secondary=role_permission, back_populates="roles", lazy="selectin")
    menus = relationship("AdminMenu", secondary=role_menu, back_populates="roles", lazy="selectin")

    def __str__(self):
        return self.name


class AdminPermission(Base):
    __tablename__ = "admin_permission"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, comment="权限名称")
    code = Column(String(100), unique=True, nullable=False, comment="权限编码，如 user:read")
    description = Column(String(255), default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    roles = relationship("AdminRole", secondary=role_permission, back_populates="permissions", lazy="selectin")

    def __str__(self):
        return f"{self.name} ({self.code})"


class AdminMenu(Base):
    __tablename__ = "admin_menu"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, comment="菜单名称")
    icon = Column(String(100), default="", comment="图标")
    path = Column(String(255), default="", comment="路由路径")
    parent_id = Column(Integer, ForeignKey("admin_menu.id"), nullable=True, comment="父菜单ID")
    sort_order = Column(Integer, default=0, comment="排序")
    is_visible = Column(Boolean, default=True, comment="是否可见")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    parent = relationship("AdminMenu", remote_side=[id], backref="children", lazy="selectin")
    roles = relationship("AdminRole", secondary=role_menu, back_populates="menus", lazy="selectin")

    def __str__(self):
        return self.name


class AdminOperationLog(Base):
    __tablename__ = "admin_operation_log"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("admin_user.id"), nullable=True)
    username = Column(String(100), default="", comment="操作人")
    action = Column(String(50), comment="操作类型: create/update/delete")
    resource = Column(String(100), comment="操作资源")
    detail = Column(Text, default="", comment="操作详情")
    ip_address = Column(String(50), default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("AdminUser", lazy="selectin")

    def __str__(self):
        return f"{self.username} - {self.action} - {self.resource}"
