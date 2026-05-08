from fastapi import APIRouter

from app.api.v1.endpoints import auth, users, logs, remote, workflow, department, contact, captcha, models, conversation, chat, file
from app.api.v1.endpoints import gateway_roles, gateway_organizations, gateway_api_keys, gateway_ip_filter, gateway_rate_limit, gateway_users, gateway_auth_logs, gateway_routing
from app.api.v1.endpoints import gateway_audit, gateway_metrics, gateway_fallback, gateway_menus
from app.api.v1.endpoints import dynamic_route_admin, system
from app.core.dynamic_router_registry import dynamic_router_registry

api_router = APIRouter()

# ==================== 静态路由（灰度期间注释，动态路由加载失败时回退启用） ====================
# 业务接口
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(logs.router, prefix="/logs", tags=["logs"])
api_router.include_router(remote.router, prefix="/remote", tags=["remote"])
api_router.include_router(workflow.router, prefix="/workflow", tags=["workflow"])
api_router.include_router(department.router, prefix="/department", tags=["department"])
api_router.include_router(contact.router, prefix="/contact", tags=["contact"])
api_router.include_router(captcha.router, prefix="/captcha", tags=["captcha"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(conversation.router, prefix="/conversation", tags=["conversation"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(file.router, prefix="/file", tags=["file"])

# 网关管理接口
api_router.include_router(gateway_roles.router, prefix="/gateway", tags=["gateway-roles"])
api_router.include_router(gateway_organizations.router, prefix="/gateway", tags=["gateway-organizations"])
api_router.include_router(gateway_api_keys.router, prefix="/gateway", tags=["gateway-api-keys"])
api_router.include_router(gateway_ip_filter.router, prefix="/gateway", tags=["gateway-ip-filter"])
api_router.include_router(gateway_rate_limit.router, prefix="/gateway", tags=["gateway-rate-limit"])
api_router.include_router(gateway_fallback.router, prefix="/gateway", tags=["gateway-fallback"])
api_router.include_router(gateway_users.router, prefix="/gateway", tags=["gateway-users"])
api_router.include_router(gateway_auth_logs.router, prefix="/gateway", tags=["gateway-auth-logs"])
api_router.include_router(gateway_routing.router, prefix="/gateway", tags=["gateway-routing"])
api_router.include_router(system.router, tags=["system"])

# Phase 5: 审计日志查询/统计/导出
api_router.include_router(gateway_audit.router, prefix="/gateway", tags=["gateway-audit"])

# Phase 6: Prometheus 指标 & 监控
api_router.include_router(gateway_metrics.router, tags=["gateway-metrics"])

# Phase 7: 菜单管理
api_router.include_router(gateway_menus.router, prefix="/gateway", tags=["gateway-menus"])

# ==================== 动态路由系统 ====================
# 动态路由管理 API
api_router.include_router(dynamic_route_admin.router, prefix="/gateway", tags=["gateway-dynamic-routes"])

# 注意：不再在此处 include dynamic_router_registry.router
# 因为该 router 在模块加载时为空，include_router 只是快照复制空路由
# 动态路由的注册改为在 load_all() 后通过 app.include_router 批量完成（见 main.py lifespan）


def enable_static_routes(router: APIRouter):
    """回退机制：动态路由加载失败时，重新注册静态路由

    在 main.py lifespan 中调用，当 DynamicRouterRegistry 加载 0 条路由时
    自动启用此回退，确保系统可用性不依赖种子数据完整性。

    Args:
        router: 要注册静态路由的 APIRouter 实例
    """
    import logging
    _logger = logging.getLogger(__name__)
    _logger.warning(
        "FALLBACK: Enabling static route registration — "
        "DynamicRouterRegistry loaded 0 routes. "
        "All business endpoints will be served via static registration."
    )
    # 静态路由已在上方注册（灰度期间始终启用），此函数作为日志标记
    # 未来如果静态路由被完全移除，此函数将重新注册必要的路由
