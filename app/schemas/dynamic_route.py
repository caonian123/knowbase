"""动态路由管理相关 Schema"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class DynamicRouteCreate(BaseModel):
    """创建动态路由"""
    route_key: str = Field(..., min_length=1, max_length=100, description="路由键，如 auth.login")
    path: str = Field(..., min_length=1, max_length=500, description="路由路径，如 /auth/login")
    methods: str = Field("GET", max_length=100, description="HTTP方法，逗号分隔，如 GET,POST")
    handler_ref: str = Field(..., min_length=1, max_length=500, description="处理器引用，如 app.api.v1.endpoints.auth:login")
    group: str = Field("default", max_length=100, description="路由分组")
    tags: Optional[List[str]] = Field(None, description="OpenAPI标签")
    required_permission: Optional[str] = Field(None, max_length=100, description="所需权限")
    dependencies_config: Optional[List[str]] = Field(None, description="依赖注入配置")
    guards_config: Optional[List[str]] = Field(None, description="守卫链配置")
    param_inject_config: Optional[Dict[str, Any]] = Field(None, description="参数注入规则")
    lifecycle_hooks: Optional[Dict[str, str]] = Field(None, description="生命周期钩子配置")
    enabled: bool = Field(True, description="是否启用")
    priority: int = Field(0, description="优先级")
    description: Optional[str] = Field(None, description="路由描述")


class DynamicRouteUpdate(BaseModel):
    """更新动态路由"""
    path: Optional[str] = Field(None, max_length=500)
    methods: Optional[str] = Field(None, max_length=100)
    handler_ref: Optional[str] = Field(None, max_length=500)
    group: Optional[str] = Field(None, max_length=100)
    tags: Optional[List[str]] = None
    required_permission: Optional[str] = Field(None, max_length=100)
    dependencies_config: Optional[List[str]] = None
    guards_config: Optional[List[str]] = None
    param_inject_config: Optional[Dict[str, Any]] = None
    lifecycle_hooks: Optional[Dict[str, str]] = None
    enabled: Optional[bool] = None
    priority: Optional[int] = None
    description: Optional[str] = None
    version: Optional[int] = Field(None, description="乐观锁版本号")


class DynamicRouteResponse(BaseModel):
    """动态路由响应"""
    id: int
    route_key: str
    path: str
    methods: str
    handler_ref: str
    group: str
    tags: Optional[List[str]] = None
    required_permission: Optional[str] = None
    dependencies_config: Optional[List[str]] = None
    guards_config: Optional[List[str]] = None
    param_inject_config: Optional[Dict[str, Any]] = None
    lifecycle_hooks: Optional[Dict[str, str]] = None
    enabled: bool = True
    priority: int = 0
    version: int = 1
    description: Optional[str] = None
    # 运行时状态
    is_mounted: bool = False
    state: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class DynamicRouteBatchImport(BaseModel):
    """批量导入动态路由"""
    routes: List[DynamicRouteCreate] = Field(..., min_length=1, description="路由列表")
    overwrite: bool = Field(False, description="是否覆盖已存在的路由")
