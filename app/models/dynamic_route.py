"""动态路由元数据模型
替代 router.py 中的硬编码注册，将路由定义持久化到数据库
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.database import Base


class DynamicRoute(Base):
    """动态路由元数据表"""
    __tablename__ = "sys_dynamic_routes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # 路由唯一标识，如 auth.login
    route_key = Column(String(100), unique=True, nullable=False, comment="路由键")
    # 路由路径，如 /auth/login
    path = Column(String(500), nullable=False, comment="路由路径")
    # HTTP 方法（逗号分隔），如 GET,POST
    methods = Column(String(100), nullable=False, default="GET", comment="HTTP方法")
    # 处理器引用，格式: 模块路径:函数名
    handler_ref = Column(String(500), nullable=False, comment="处理器引用")
    # 路由分组/前缀
    group = Column(String(100), nullable=False, default="default", comment="路由分组")
    # OpenAPI 标签
    tags = Column(JSONB, nullable=True, default=list, comment="OpenAPI标签")
    # 所需权限，如 gateway:admin
    required_permission = Column(String(100), nullable=True, comment="所需权限")
    # 依赖注入配置
    dependencies_config = Column(JSONB, nullable=True, default=list, comment="依赖注入配置")
    # 守卫链配置
    guards_config = Column(JSONB, nullable=True, default=list, comment="守卫链配置")
    # 参数注入规则
    param_inject_config = Column(JSONB, nullable=True, default=dict, comment="参数注入规则")
    # 生命周期钩子配置
    lifecycle_hooks = Column(JSONB, nullable=True, default=dict, comment="生命周期钩子配置")
    # 是否启用
    enabled = Column(Boolean, nullable=False, default=True)
    # 优先级（数值越大越优先）
    priority = Column(Integer, nullable=False, default=0)
    # 乐观锁版本号
    version = Column(Integer, nullable=False, default=1)
    # 描述
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
