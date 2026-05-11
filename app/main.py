import asyncio
import time
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.middleware.sessions import SessionMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import engine
from app.core.elasticsearch import get_es_client, close_es_client, ensure_index_template
from app.api.v1.router import api_router
from app.middleware.access_log import AccessLogMiddleware
from app.middleware.response_wrapper import ResponseWrapperMiddleware
from app.middleware.audit_log import AuditLogMiddleware
from app.middleware.enhanced_auth import EnhancedAuthMiddleware
from app.middleware.rate_limit_fuse import RateLimitFuseMiddleware
from app.middleware.dynamic_routing import DynamicRoutingMiddleware
from app.admin.setup import setup_admin

# 应用启动时间
_start_time = time.time()


async def _run_audit_worker():
    """AuditWorker 后台任务包装器"""
    from app.workers import audit_worker, AuditLogArchiver
    try:
        await AuditLogArchiver.create_archive_tables()
    except Exception as e:
        logging.getLogger(__name__).warning(f"Failed to create audit archive tables: {e}")
    await audit_worker.start()
    # 保持运行直到被取消
    try:
        while True:
            await asyncio.sleep(3600)
            await AuditLogArchiver.archive_hot_data()
    except asyncio.CancelledError:
        pass



@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""

    # 初始化数据库表
    # try:
    #     async with engine.begin() as conn:
    #         from app.models import Base
    #         await conn.run_sync(Base.metadata.create_all)
    # except Exception as e:
    #     logging.getLogger(__name__).warning(f"Failed to initialize database tables: {e}", exc_info=True)

    # 启动配置热更新监听
    from app.services.config_watcher import config_watcher

    try:
        await config_watcher.start()
    except Exception as e:
        logging.warning(f"Failed to start ConfigWatcher: {e}")

    # ==================== 动态路由系统初始化 ====================
    from app.core.dynamic_router_registry import dynamic_router_registry

    # 绑定 app 引用，使动态路由可直接注册到 app.routes（绕过 include_router 的快照复制限制）
    dynamic_router_registry.bind_app(app, settings.API_PREFIX)

    # 注册全局守卫
    from app.core.route_guards import (
        permission_guard, rate_limit_guard,
        ip_filter_guard, maintenance_guard,
    )
    dynamic_router_registry.register_guard("permission", permission_guard)
    dynamic_router_registry.register_guard("rate_limit", rate_limit_guard)
    dynamic_router_registry.register_guard("ip_filter", ip_filter_guard)
    dynamic_router_registry.register_guard("maintenance", maintenance_guard)

    # 注册依赖注入工厂（P1-7）
    from app.dependencies.auth import get_current_user, get_current_active_user
    from app.core.database import get_db

    def current_user_factory():
        return get_current_user

    def current_active_user_factory():
        return get_current_active_user

    def db_session_factory():
        return get_db

    dynamic_router_registry.register_dependency_factory(
        "current_user", current_user_factory
    )
    dynamic_router_registry.register_dependency_factory(
        "current_active_user", current_active_user_factory
    )
    dynamic_router_registry.register_dependency_factory(
        "db_session", db_session_factory
    )

    # 从数据库加载所有动态路由（load_all 内部会调用 app.include_router 批量注册）
    try:
        await dynamic_router_registry.load_all()
        if dynamic_router_registry.route_count == 0:
            logging.getLogger(__name__).warning(
                "No dynamic routes loaded from database! "
                "Ensure 'sys_dynamic_routes' table exists and has enabled route records. "
                "Run: alembic upgrade head"
            )
        else:
            logging.getLogger(__name__).info(
                f"Dynamic routes loaded & registered: {dynamic_router_registry.route_count}"
            )
    except Exception as e:
        logging.getLogger(__name__).error(
            f"Failed to load dynamic routes: {e}\n"
            f"This likely means the 'sys_dynamic_routes' table does not exist. "
            f"Run 'alembic upgrade head' to create it and seed route data.",
            exc_info=True,
        )

    # 注册 ConfigWatcher 路由增量更新处理器
    async def _on_routing_endpoint_update(config_key: str, action: str):
        """路由端点级配置变更回调（增量更新）"""
        if not config_key.startswith("endpoint:"):
            return
        route_key = config_key.split(":", 1)[1]
        try:
            if action == "delete":
                await dynamic_router_registry.remove_route(route_key)
            else:
                # 从数据库重新加载该路由
                from app.models.dynamic_route import DynamicRoute
                from app.core.database import AsyncSessionLocal
                from sqlalchemy import select
                async with AsyncSessionLocal() as db:
                    result = await db.execute(
                        select(DynamicRoute).where(DynamicRoute.route_key == route_key)
                    )
                    route_meta = result.scalar_one_or_none()
                if route_meta:
                    if route_meta.enabled:
                        await dynamic_router_registry.update_route(route_key, route_meta)
                    else:
                        await dynamic_router_registry.remove_route(route_key)
                else:
                    # 数据库中已不存在，从运行时移除
                    await dynamic_router_registry.remove_route(route_key)
        except Exception as e:
            logging.getLogger(__name__).error(
                f"Dynamic route update callback error for {route_key}: {e}"
            )

    config_watcher.register_handler("routing", _on_routing_endpoint_update)

    # 启动 HealthChecker
    health_checker_task = None
    try:
        from app.services.service_discovery import health_checker
        health_checker_task = asyncio.create_task(health_checker.start())
        logging.getLogger(__name__).info("HealthChecker started")
    except Exception as e:
        logging.warning(f"Failed to start HealthChecker: {e}")

    # 预热 IP 黑白名单缓存（DB → Redis）
    try:
        from app.core.database import AsyncSessionLocal
        from app.services.ip_filter_service import IPFilterService
        async with AsyncSessionLocal() as db:
            ip_svc = IPFilterService(db=db)
            await ip_svc._load_to_cache()
        logging.getLogger(__name__).info("IP filter cache preloaded from database")
    except Exception as e:
        logging.getLogger(__name__).warning(f"Failed to preload IP filter cache: {e}")

    # 启动 AuditWorker（后台消费 Redis Stream → PG + ES）
    audit_worker_task = None
    try:
        from app.workers import audit_worker
        audit_worker_task = asyncio.create_task(_run_audit_worker())
        logging.getLogger(__name__).info("AuditWorker started")
    except Exception as e:
        logging.warning(f"Failed to start AuditWorker: {e}")

    yield

    if health_checker_task:
        health_checker_task.cancel()
        try:
            await health_checker_task
        except (asyncio.CancelledError, Exception):
            pass
        try:
            from app.services.service_discovery import health_checker
            health_checker.stop()
        except (asyncio.CancelledError, Exception):
            pass

    if audit_worker_task:
        audit_worker_task.cancel()
        try:
            await audit_worker_task
        except (asyncio.CancelledError, Exception):
            pass
        try:
            from app.workers import audit_worker
            await audit_worker.stop()
        except (asyncio.CancelledError, Exception):
            pass

    try:
        await config_watcher.stop()
    except (asyncio.CancelledError, Exception):
        pass

    try:
        from app.core.dynamic_router_registry import dynamic_router_registry
        await dynamic_router_registry.discard_all()
    except (asyncio.CancelledError, Exception):
        pass

    # 关闭时：释放连接
    await close_es_client()
    await engine.dispose()
    from app.core.redis_client import close_redis
    await close_redis()

    # 关闭共享代理 Session
    try:
        from app.middleware.dynamic_routing import close_proxy_session
        await close_proxy_session()
    except Exception:
        pass


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    openapi_url=f"{settings.API_PREFIX}/openapi.json",
    redirect_slashes=False,
    lifespan=lifespan,
)

# Session 中间件（sqladmin 认证需要）
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册中间件（注意：后注册先执行，执行顺序：AuditLog → EnhancedAuth → RateLimitFuse → DynamicRouting → ResponseWrapper → AccessLog）
# 所有网关中间件始终注册，内部通过 settings 开关控制是否跳过处理，确保中间件管道完整不断裂
app.add_middleware(AccessLogMiddleware)
app.add_middleware(ResponseWrapperMiddleware)
app.add_middleware(DynamicRoutingMiddleware)
app.add_middleware(RateLimitFuseMiddleware)
app.add_middleware(EnhancedAuthMiddleware)
app.add_middleware(AuditLogMiddleware)

# 挂载静态文件
app.mount("/static/admin", StaticFiles(directory="app/static/admin"), name="admin-static")

# ES 日志页面（在 admin 之前注册，避免路由冲突）
from app.admin.es_log_view import es_log_page
app.add_api_route("/admin/es-logs", es_log_page, methods=["GET"], include_in_schema=False)

# 注册 Admin 后台
setup_admin(app)

# 注册路由
app.include_router(api_router, prefix=settings.API_PREFIX)


# ==================== 全局异常处理器 ====================

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """统一 HTTP 异常响应格式"""
    request_id = getattr(request.state, "request_id", "")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "message": exc.detail,
            "data": None,
            "request_id": request_id,
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """统一未捕获异常响应格式"""
    import logging
    logging.getLogger(__name__).exception(f"Unhandled exception: {exc}")
    request_id = getattr(request.state, "request_id", "")
    return JSONResponse(
        status_code=500,
        content={
            "code": 500,
            "message": "Internal Server Error",
            "data": None,
            "request_id": request_id,
        },
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """统一参数校验异常响应格式"""
    request_id = getattr(request.state, "request_id", "")
    return JSONResponse(
        status_code=400,
        content={
            "code": 400,
            "message": str(exc),
            "data": None,
            "request_id": request_id,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """统一请求参数校验失败响应格式"""
    errors = exc.errors()
    # 拼接所有校验错误信息
    messages = []
    for err in errors:
        loc = " -> ".join(str(l) for l in err.get("loc", []))
        msg = err.get("msg", "")
        messages.append(f"{loc}: {msg}" if loc else msg)
    message = "; ".join(messages) if messages else "请求参数校验失败"
    request_id = getattr(request.state, "request_id", "")
    return JSONResponse(
        status_code=422,
        content={
            "code": 422,
            "message": message,
            "data": errors,
            "request_id": request_id,
        },
    )


@app.get("/health")
async def health_check():
    """健康检查端点（含 version + uptime）"""
    uptime_seconds = round(time.time() - _start_time, 1)
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "uptime": uptime_seconds,
    }


@app.get(f"{settings.API_PREFIX}/debug/routes", include_in_schema=False)
async def debug_routes():
    """诊断端点：列出 app.routes 中所有已注册路由"""
    from fastapi.routing import APIRoute as FastAPIRoute
    routes_info = []
    for r in app.routes:
        if isinstance(r, FastAPIRoute):
            routes_info.append({
                "type": "APIRoute",
                "path": r.path,
                "methods": list(r.methods) if r.methods else [],
                "name": r.name,
                "summary": r.summary,
            })
        else:
            routes_info.append({
                "type": type(r).__name__,
                "path": getattr(r, "path", "N/A"),
            })

    # 动态路由注册表状态
    from app.core.dynamic_router_registry import dynamic_router_registry
    registry_info = {
        "route_count": dynamic_router_registry.route_count,
        "is_loaded": dynamic_router_registry.is_loaded,
        "has_app_binding": dynamic_router_registry._app is not None,
        "included_in_app": dynamic_router_registry._included_in_app,
        "prefix": dynamic_router_registry._prefix,
        "internal_routes": len(dynamic_router_registry._router.routes),
        "app_routes_mapped": len(dynamic_router_registry._app_route_map),
    }

    return {
        "total_app_routes": len(app.routes),
        "registry": registry_info,
        "routes": routes_info,
    }
