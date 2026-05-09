"""网关管理相关 Schema"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Union
from datetime import datetime


# ==================== 权限管理 ====================

class PermissionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="权限标识，格式 resource:action")
    description: Optional[str] = Field(None, max_length=255, description="权限描述")


class PermissionUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=255)


class PermissionResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# ==================== 角色管理 ====================

class RoleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50, description="角色标识")
    description: Optional[str] = Field(None, max_length=255, description="角色描述")


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    description: Optional[str] = Field(None, max_length=255)


class RoleResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class RoleWithPermissions(RoleResponse):
    permissions: List[PermissionResponse] = []

    model_config = {"from_attributes": True}




# ==================== 用户角色关联 ====================

class UserRoleAssign(BaseModel):
    role_ids: List[int] = Field(..., description="角色ID列表")


class UserRoleResponse(BaseModel):
    user_id: str
    roles: List[RoleResponse]


# ==================== 角色权限关联 ====================

class RolePermissionAssign(BaseModel):
    permission_ids: List[int] = Field(..., description="权限ID列表")


# ==================== 组织机构 ====================

class OrganizationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="组织名称")
    code: str = Field(..., min_length=1, max_length=100, description="组织编码")
    parent_id: Optional[int] = Field(None, description="上级组织ID")
    description: Optional[str] = None
    leader: Optional[str] = Field(None, max_length=100)
    sort_order: int = 0


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    code: Optional[str] = Field(None, max_length=100)
    parent_id: Optional[int] = None
    description: Optional[str] = None
    leader: Optional[str] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class OrganizationResponse(BaseModel):
    id: int
    name: str
    code: str
    parent_id: Optional[int] = None
    path: Optional[str] = None
    level: Optional[int] = None
    description: Optional[str] = None
    leader: Optional[str] = None
    sort_order: int = 0
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    children: List["OrganizationResponse"] = []

    class Config:
        from_attributes = True


# ==================== API Key 管理 ====================

class APIKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Key名称")
    description: Optional[str] = None
    permissions: Optional[List[str]] = None
    expires_in: Optional[int] = Field(None, description="有效期(秒)，None表示永不过期")


class APIKeyResponse(BaseModel):
    id: int
    name: Optional[str] = None
    description: Optional[str] = None
    permissions: Optional[List[str]] = None
    is_active: bool = True
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class APIKeyCreateResponse(APIKeyResponse):
    raw_key: str = Field(..., description="原始Key值（仅创建时返回一次）")


# ==================== IP 黑白名单 ====================

class IPWhitelistCreate(BaseModel):
    ip_address: str = Field(..., max_length=50, description="IP地址或CIDR")
    description: Optional[str] = Field(None, max_length=255)
    expires_at: Optional[datetime] = None


class IPWhitelistResponse(BaseModel):
    id: int
    ip_address: str
    description: Optional[str] = None
    created_by: Optional[str] = None
    expires_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class IPBlacklistCreate(BaseModel):
    ip_address: str = Field(..., max_length=50, description="IP地址或CIDR")
    description: Optional[str] = Field(None, max_length=255)
    expires_at: Optional[datetime] = None


class IPBlacklistResponse(BaseModel):
    id: int
    ip_address: str
    description: Optional[str] = None
    created_by: Optional[str] = None
    expires_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 限流配置 ====================

class RateLimitConfigCreate(BaseModel):
    config_key: str = Field(..., max_length=255, description="配置键")
    config_type: str = Field(..., description="global/endpoint/user/ip")
    qps_limit: Optional[int] = None
    tps_limit: Optional[int] = None
    concurrency_limit: Optional[int] = None
    algorithm: Optional[str] = Field(None, description="token_bucket/leaky_bucket/sliding_window")
    burst: Optional[int] = None
    window_size: Optional[int] = Field(None, description="窗口大小(秒)")
    enabled: bool = True


class RateLimitConfigUpdate(BaseModel):
    qps_limit: Optional[int] = None
    tps_limit: Optional[int] = None
    concurrency_limit: Optional[int] = None
    algorithm: Optional[str] = None
    burst: Optional[int] = None
    window_size: Optional[int] = None
    enabled: Optional[bool] = None


class RateLimitConfigResponse(BaseModel):
    id: int
    config_key: str
    config_type: str
    qps_limit: Optional[int] = None
    tps_limit: Optional[int] = None
    concurrency_limit: Optional[int] = None
    algorithm: Optional[str] = None
    burst: Optional[int] = None
    window_size: Optional[int] = None
    enabled: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 熔断器配置 ====================

class CircuitBreakerConfigCreate(BaseModel):
    endpoint: str = Field(..., max_length=255, description="接口路径")
    failure_threshold: float = Field(0.5, description="失败率阈值")
    recovery_timeout: int = Field(60, description="恢复超时(秒)")
    success_threshold: int = Field(5, description="半开状态成功阈值")
    min_requests: int = Field(10, description="最小请求数")
    slow_call_threshold: Optional[int] = Field(None, description="慢调用阈值(ms)")
    slow_call_rate_threshold: Optional[float] = Field(None, description="慢调用比率阈值")
    enabled: bool = True


class CircuitBreakerConfigUpdate(BaseModel):
    failure_threshold: Optional[float] = None
    recovery_timeout: Optional[int] = None
    success_threshold: Optional[int] = None
    min_requests: Optional[int] = None
    slow_call_threshold: Optional[int] = None
    slow_call_rate_threshold: Optional[float] = None
    enabled: Optional[bool] = None


class CircuitBreakerConfigResponse(BaseModel):
    id: int
    endpoint: str
    failure_threshold: float
    recovery_timeout: int
    success_threshold: int
    min_requests: int
    slow_call_threshold: Optional[int] = None
    slow_call_rate_threshold: Optional[float] = None
    enabled: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 降级配置 ====================

class FallbackConfigCreate(BaseModel):
    endpoint: str = Field(..., max_length=255)
    strategy: str = Field(..., description="default_response/retry/async_buffer")
    default_response: Optional[dict] = None
    retry_times: int = 3
    retry_interval: int = Field(1000, description="毫秒")
    retry_backoff: str = Field("exponential", description="fixed/exponential/random")
    retry_max_interval: int = 10000
    buffer_queue_size: int = 1000
    enabled: bool = True


class FallbackConfigUpdate(BaseModel):
    strategy: Optional[str] = None
    default_response: Optional[dict] = None
    retry_times: Optional[int] = None
    retry_interval: Optional[int] = None
    retry_backoff: Optional[str] = None
    retry_max_interval: Optional[int] = None
    buffer_queue_size: Optional[int] = None
    enabled: Optional[bool] = None


class FallbackConfigResponse(BaseModel):
    id: int
    endpoint: str
    strategy: str
    default_response: Optional[dict] = None
    retry_times: int
    retry_interval: int
    retry_backoff: str
    retry_max_interval: int
    buffer_queue_size: int
    enabled: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 认证日志 ====================

class AuthLogResponse(BaseModel):
    id: int
    user_id: Optional[str] = None
    auth_type: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    request_path: Optional[str] = None
    status: str
    failure_reason: Optional[str] = None
    created_at: Optional[datetime] = None

    @field_validator("ip_address", mode="before")
    @classmethod
    def coerce_ip_address(cls, v):
        if v is not None and not isinstance(v, str):
            return str(v)
        return v

    class Config:
        from_attributes = True


# ==================== 路由配置 ====================

class RoutingConfigCreate(BaseModel):
    route_id: str = Field(..., max_length=50, description="路由ID")
    name: str = Field(..., max_length=100, description="路由名称")
    description: Optional[str] = None
    match_config: dict = Field(..., description="匹配规则")
    target_config: dict = Field(..., description="目标配置")
    weight: int = Field(0, description="权重")
    priority: int = Field(0, description="优先级")
    enabled: bool = True


class RoutingConfigUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    match_config: Optional[dict] = None
    target_config: Optional[dict] = None
    weight: Optional[int] = None
    priority: Optional[int] = None
    enabled: Optional[bool] = None


class RoutingConfigResponse(BaseModel):
    id: int
    route_id: str
    name: str
    description: Optional[str] = None
    match_config: Optional[dict] = None
    target_config: Optional[dict] = None
    weight: int = 0
    priority: int = 0
    enabled: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 服务节点 ====================

class ServiceNodeCreate(BaseModel):
    node_id: str = Field(..., max_length=50, description="节点ID")
    service_name: str = Field(..., max_length=100, description="服务名称")
    address: str = Field(..., max_length=500, description="节点地址")
    weight: int = Field(1, description="权重")
    health_check_config: Optional[dict] = None
    exclusion_rules: Optional[List[dict]] = None
    is_enabled: bool = True


class ServiceNodeUpdate(BaseModel):
    address: Optional[str] = None
    weight: Optional[int] = None
    health_check_config: Optional[dict] = None
    exclusion_rules: Optional[List[dict]] = None
    is_enabled: Optional[bool] = None


class ServiceNodeResponse(BaseModel):
    id: int
    node_id: str
    service_name: str
    address: str
    weight: int = 1
    is_healthy: bool = True
    is_enabled: bool = True
    health_check_config: Optional[dict] = None
    exclusion_rules: Optional[List[dict]] = None
    last_health_check: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 灰度发布 ====================

class CanaryReleaseCreate(BaseModel):
    release_id: str = Field(..., max_length=50, description="发布ID")
    service_name: str = Field(..., max_length=100, description="服务名称")
    config: dict = Field(..., description="发布配置(stages)")


class CanaryReleaseResponse(BaseModel):
    id: int
    release_id: str
    service_name: str
    config: Optional[dict] = None
    status: str
    current_stage: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 服务配置 ====================

class ServiceConfigCreate(BaseModel):
    service_name: str = Field(..., max_length=100, description="服务名称")
    load_balancer_strategy: str = Field("weighted_round_robin", description="负载均衡策略")
    failover_config: Optional[dict] = None


class ServiceConfigUpdate(BaseModel):
    load_balancer_strategy: Optional[str] = None
    failover_config: Optional[dict] = None


class ServiceConfigResponse(BaseModel):
    id: int
    service_name: str
    load_balancer_strategy: str
    failover_config: Optional[dict] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 用户管理（网关扩展） ====================

class UserManageCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., max_length=100)
    password: str = Field(..., min_length=6)
    role: str = "user"
    permissions: Optional[List[str]] = None
    org_id: Optional[int] = None


class UserManageUpdate(BaseModel):
    email: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    permissions: Optional[List[str]] = None
    is_active: Optional[bool] = None
    org_id: Optional[int] = None


class UserManageResponse(BaseModel):
    id: str
    username: str
    email: str
    avatar: Optional[str] = None
    role: str = "user"
    permissions: Optional[List[str]] = None
    is_active: bool = True
    org_id: Optional[int] = None
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    roles: List[RoleResponse] = []

    @field_validator('org_id', mode='before')
    @classmethod
    def coerce_org_id(cls, v):
        """将 DB varchar 类型的 org_id 转换为 int"""
        if v is None:
            return None
        try:
            return int(v)
        except (ValueError, TypeError):
            return None

    class Config:
        from_attributes = True


# ==================== 审计日志查询 (Phase 5) ====================

class AuditLogQueryParams(BaseModel):
    """审计日志查询参数"""
    start_time: Optional[str] = Field(None, description="开始时间 (ISO 8601)")
    end_time: Optional[str] = Field(None, description="结束时间 (ISO 8601)")
    keyword: Optional[str] = Field(None, description="关键词搜索")
    method: Optional[str] = Field(None, description="HTTP 方法")
    path: Optional[str] = Field(None, description="请求路径")
    status_code: Optional[int] = Field(None, description="状态码")
    client_ip: Optional[str] = Field(None, description="客户端 IP")
    user_id: Optional[str] = Field(None, description="用户 ID")
    module: Optional[str] = Field(None, description="模块: auth/rate_limit/circuit_breaker/routing/gateway/api")
    phase: Optional[str] = Field(None, description="阶段")
    auth_type: Optional[str] = Field(None, description="认证类型")
    min_duration: Optional[float] = Field(None, description="最小耗时(ms)")
    max_duration: Optional[float] = Field(None, description="最大耗时(ms)")
    skip: int = Field(0, ge=0, description="偏移量")
    limit: int = Field(20, ge=1, le=100, description="每页数量")


class AuditLogResponse(BaseModel):
    """审计日志响应"""
    timestamp: Optional[str] = None
    request_id: Optional[str] = None
    method: Optional[str] = None
    path: Optional[str] = None
    full_url: Optional[str] = None
    status_code: Optional[int] = None
    duration_ms: Optional[float] = None
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    user_id: Optional[str] = None
    username: Optional[str] = None
    auth_type: Optional[str] = None
    phase: Optional[str] = None
    module: Optional[str] = None


class AuditLogQueryResult(BaseModel):
    """审计日志查询结果"""
    total: int = 0
    items: List[AuditLogResponse] = []
    skip: int = 0
    limit: int = 20


class AuditStatsResponse(BaseModel):
    """审计统计响应"""
    total_requests: int = 0
    avg_duration: Optional[float] = None
    status_distribution: List[Dict[str, Any]] = []
    module_distribution: List[Dict[str, Any]] = []
    method_distribution: List[Dict[str, Any]] = []
    top_slow_paths: List[Dict[str, Any]] = []
    time_series: List[Dict[str, Any]] = []


class AnomalySlowResponse(BaseModel):
    """慢响应异常"""
    timestamp: Optional[str] = None
    request_id: Optional[str] = None
    method: Optional[str] = None
    path: Optional[str] = None
    status_code: Optional[int] = None
    duration_ms: Optional[float] = None
    client_ip: Optional[str] = None
    user_id: Optional[str] = None
    module: Optional[str] = None


class AnomalyErrorSpike(BaseModel):
    """错误率突增异常"""
    timestamp: Optional[str] = None
    total_requests: int = 0
    error_count: int = 0
    error_rate: float = 0.0


class AuditExportRequest(BaseModel):
    """审计日志导出请求"""
    format: str = Field("csv", description="导出格式: csv/json/xlsx")
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    keyword: Optional[str] = None
    method: Optional[str] = None
    path: Optional[str] = None
    status_code: Optional[int] = None
    client_ip: Optional[str] = None
    user_id: Optional[str] = None
    module: Optional[str] = None
