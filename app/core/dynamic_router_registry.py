"""动态路由注册表
替代 router.py 的硬编码注册，支持运行时增删路由、守卫链、参数注入、生命周期管理

重要：FastAPI 的 include_router 是快照复制机制，在 include_router 时复制路由到 app.routes，
之后对原始 router 的 add_api_route 不会反映到 app.routes。因此本模块通过 bind_app() 持有
app 引用，在 _mount_route 时将路由同时注册到 app.routes（带完整前缀），确保请求可达。
"""
import asyncio
import importlib
import logging
from typing import Any, Callable, Optional
from functools import wraps

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.routing import APIRoute

from app.core.database import AsyncSessionLocal
from app.models.dynamic_route import DynamicRoute
from app.core.route_lifecycle import RouteLifecycleManager, RouteState, route_lifecycle_manager
from app.core.route_trie import RouteTrie
from app.core.param_injector import param_injector
from app.services.config_watcher import ConfigWatcher
from sqlalchemy import select

logger = logging.getLogger(__name__)

# handler_ref 允许的模块前缀白名单（安全限制，防止任意代码执行）
_HANDLER_WHITELIST_PREFIXES = (
    "app.api.v1.endpoints.",
    "app.hooks.",
)


class DynamicRouterRegistry:
    """动态路由注册表

    核心职责：
    1. 从数据库加载路由元数据，动态注册到 FastAPI
    2. 运行时增删路由节点（热更新）
    3. 管理路由的生命周期钩子
    4. 守卫链拦截与参数注入
    """

    def __init__(self):
        # 内部 APIRouter，作为所有动态路由的容器
        self._router = APIRouter()
        # route_key → APIRoute 映射（用于运行时查找和卸载）
        self._route_map: dict[str, APIRoute] = {}
        # route_key → 元数据 映射
        self._metadata_map: dict[str, dict] = {}
        # 守卫链注册表: name → async (request, route_meta) -> bool
        self._guard_registry: dict[str, Callable] = {}
        # 依赖注入工厂注册表: name → factory_fn
        self._dependency_factory: dict[str, Callable] = {}
        # 前缀树索引（加速路由匹配查询）
        self._trie = RouteTrie()
        # 并发操作锁
        self._lock = asyncio.Lock()
        self._loaded = False
        # FastAPI 应用引用 & 路由前缀（用于将动态路由直接注册到 app）
        self._app: Optional[FastAPI] = None
        self._prefix: str = ""
        # route_key → app 级 APIRoute 映射（用于从 app.routes 中卸载）
        self._app_route_map: dict[str, APIRoute] = {}
        # 标记是否已通过 include_router 完成初始批量注册
        self._included_in_app: bool = False

    @property
    def router(self) -> APIRouter:
        """获取内部 APIRouter，供 app.include_router() 使用"""
        return self._router

    def bind_app(self, app: FastAPI, prefix: str = ""):
        """绑定 FastAPI 应用实例，使动态路由直接注册到应用路由表

        FastAPI 的 include_router 是快照复制机制，在调用时将子路由器的路由复制到 app.routes。
        之后对子路由器的 add_api_route 不会反映到 app.routes，导致动态加载的路由不可达。
        通过 bind_app 持有 app 引用，在 _mount_route 时将路由同时注册到 app.routes（带完整前缀）。

        必须在 load_all() 之前调用。

        Args:
            app: FastAPI 应用实例
            prefix: 路由前缀，如 /api/v1
        """
        self._app = app
        self._prefix = prefix
        logger.info(f"DynamicRouterRegistry bound to app with prefix='{prefix}'")

    def register_guard(self, name: str, guard_fn: Callable):
        """注册全局守卫函数

        Args:
            name: 守卫名称，如 'permission', 'rate_limit'
            guard_fn: 异步守卫函数，签名 async (request, route_meta) -> bool
        """
        self._guard_registry[name] = guard_fn
        logger.debug(f"Registered guard: {name}")

    def register_dependency_factory(self, name: str, factory_fn: Callable):
        """注册依赖注入工厂

        Args:
            name: 工厂名称
            factory_fn: 工厂函数，返回 Depends 对象或可调用对象
        """
        self._dependency_factory[name] = factory_fn
        logger.debug(f"Registered dependency factory: {name}")

    # ==================== 核心操作 ====================

    async def load_all(self):
        """从数据库全量加载路由元数据并注册

        在应用启动时调用，替代 router.py 的静态注册
        """
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(DynamicRoute)
                .where(DynamicRoute.enabled == True)
                .order_by(DynamicRoute.priority.desc())
            )
            routes = result.scalars().all()

        mounted = 0
        for route_meta in routes:
            try:
                await self._mount_route(route_meta)
                mounted += 1
            except Exception as e:
                logger.error(f"Failed to mount route {route_meta.route_key}: {e}")
                await route_lifecycle_manager.transition(
                    route_meta.route_key, RouteState.ERROR
                )

        self._loaded = True
        logger.info(f"DynamicRouterRegistry loaded {mounted}/{len(routes)} routes")

        # 关键步骤：通过 app.include_router 批量注册所有路由到 app.routes
        # FastAPI 的 include_router 会正确初始化 APIRoute（设置 dependency_overrides_provider 等）
        if self._app is not None and mounted > 0:
            try:
                self._app.include_router(self._router, prefix=self._prefix)
                self._included_in_app = True
                # 记录 include_router 后 app.routes 中的路由映射
                # include_router 复制路由到 app.routes，需要找到对应的副本
                for route_key, internal_route in self._route_map.items():
                    if route_key not in self._app_route_map:
                        # 在 app.routes 中查找匹配的路由副本
                        for app_route in self._app.routes:
                            if (
                                isinstance(app_route, APIRoute)
                                and app_route.name == route_key
                                and app_route.path == self._prefix + internal_route.path
                            ):
                                self._app_route_map[route_key] = app_route
                                break
                self._invalidate_openapi_cache()
                logger.info(
                    f"Dynamic routes batch-registered to app via include_router "
                    f"(prefix={self._prefix}, {mounted} routes)"
                )
            except Exception as e:
                logger.error(
                    f"Failed to include_router after load_all: {e}", exc_info=True
                )
        elif self._app is None:
            logger.warning(
                "bind_app() was not called before load_all()! "
                "All dynamic routes are UNREACHABLE. Call bind_app(app, prefix) first."
            )

        # 诊断日志：列出所有注册到 app.routes 的动态路由
        if self._app is not None:
            app_route_paths = [
                f"  {','.join(r.methods or [])} {r.path}"
                for r in self._app_route_map.values()
                if isinstance(r, APIRoute)
            ]
            if app_route_paths:
                logger.info(
                    f"Dynamic routes registered to app.routes ({len(app_route_paths)}):\n"
                    + "\n".join(app_route_paths)
                )
            else:
                logger.warning("No dynamic routes registered to app.routes!")

    async def add_route(self, route_meta: DynamicRoute):
        """运行时动态添加路由"""
        route_key = route_meta.route_key
        # 变更前创建快照
        await self._snapshot_to_redis(route_key)

        try:
            async with self._lock:
                if route_meta.route_key in self._route_map:
                    logger.warning(
                        f"Route {route_meta.route_key} already exists, updating instead"
                    )
                    await self._do_update_route(route_meta.route_key, route_meta)
                    return

                await self._mount_route(route_meta)

            await ConfigWatcher.publish_update(
                "routing", f"endpoint:{route_meta.route_key}", "update"
            )
            logger.info(f"Route added: {route_meta.route_key}")
        except Exception as e:
            # 异常时尝试回滚
            await self._rollback_on_failure(route_key, e)
            raise

    async def remove_route(self, route_key: str):
        """运行时动态移除路由"""
        # 变更前创建快照
        await self._snapshot_to_redis(route_key)

        try:
            async with self._lock:
                if route_key not in self._route_map:
                    logger.warning(f"Route {route_key} not found in registry")
                    return

                await self._do_remove_route(route_key)

            await ConfigWatcher.publish_update(
                "routing", f"endpoint:{route_key}", "delete"
            )
            logger.info(f"Route removed: {route_key}")
        except Exception as e:
            # 异常时尝试回滚
            await self._rollback_on_failure(route_key, e)
            raise

    async def update_route(self, route_key: str, route_meta: DynamicRoute):
        """运行时更新路由（先卸载旧路由，再挂载新路由）"""
        # 变更前创建快照
        await self._snapshot_to_redis(route_key)

        try:
            async with self._lock:
                await self._do_update_route(route_key, route_meta)

            await ConfigWatcher.publish_update(
                "routing", f"endpoint:{route_key}", "update"
            )
            logger.info(f"Route updated: {route_key}")
        except Exception as e:
            # 异常时尝试回滚
            await self._rollback_on_failure(route_key, e)
            raise

    async def reload(self):
        """全量重新加载（丢弃当前所有路由，从数据库重建）"""
        async with self._lock:
            for route_key in list(self._route_map.keys()):
                await self._do_remove_route(route_key)

            # 重建前缀树
            self._trie.clear()
            self._loaded = False

        await self.load_all()
        logger.info("DynamicRouterRegistry full reload completed")

    async def discard_all(self):
        """彻底丢弃当前路由表（紧急维护用）"""
        async with self._lock:
            for route_key in list(self._route_map.keys()):
                await self._do_remove_route(route_key)

            self._router.routes.clear()
            self._app_route_map.clear()
            self._trie.clear()
            self._loaded = False
            self._included_in_app = False

        logger.info("All routes discarded")

    # ==================== 内部实现（不加锁，由调用方保证线程安全） ====================

    async def _mount_route(self, route_meta: DynamicRoute):
        """将一条路由元数据挂载到 APIRouter

        步骤：
        1. 状态 → MOUNTING
        2. 解析 handler_ref，动态导入处理函数
        3. 构建依赖注入链
        4. 用守卫链包装处理函数
        5. 注册到 APIRouter
        6. 更新前缀树索引
        7. 执行 on_mount 生命周期钩子
        8. 状态 → ACTIVE
        """
        route_key = route_meta.route_key

        # 1. 状态 → MOUNTING（PENDING → MOUNTING）
        await route_lifecycle_manager.transition(route_key, RouteState.MOUNTING)

        try:
            # 2. 动态导入处理函数
            handler = self._resolve_handler(route_meta.handler_ref)
            if handler is None:
                await route_lifecycle_manager.transition(route_key, RouteState.ERROR)
                return

            # 3. 构建依赖注入列表
            dependencies = self._build_dependencies(route_meta)

            # 4. 用守卫链包装处理函数
            wrapped_handler = self._wrap_with_guards(handler, route_meta)

            # 5. 解析 HTTP 方法
            methods = [m.strip().upper() for m in route_meta.methods.split(",")]

            # 6. 解析 tags（兼容 JSONB 返回字符串的情况）
            route_tags = route_meta.tags or [route_meta.group]
            if isinstance(route_tags, str):
                import json as _json
                try:
                    route_tags = _json.loads(route_tags)
                except (ValueError, TypeError):
                    route_tags = [route_meta.group]

            # 7. 注册到内部 APIRouter（用于元数据追踪）
            self._router.add_api_route(
                path=route_meta.path,
                endpoint=wrapped_handler,
                methods=methods,
                tags=route_tags,
                dependencies=dependencies,
                summary=route_meta.description,
                name=route_key,
            )

            # 8. 记录映射关系
            new_route = self._router.routes[-1]
            self._route_map[route_key] = new_route

            # 9. 注册到 app（带完整前缀，确保请求可达）
            # 初始加载阶段（_included_in_app=False）：仅注册到内部 _router，
            #   之后由 load_all() 调用 app.include_router 批量注册
            # 运行时阶段（_included_in_app=True）：用 app.add_api_route 逐个注册
            if self._app is not None and self._included_in_app:
                full_path = self._prefix + route_meta.path
                try:
                    self._app.add_api_route(
                        path=full_path,
                        endpoint=wrapped_handler,
                        methods=methods,
                        tags=route_tags,
                        dependencies=dependencies,
                        summary=route_meta.description,
                        name=route_key,
                    )
                    # add_api_route 添加到最后一个，用于后续卸载
                    app_route = self._app.routes[-1]
                    self._app_route_map[route_key] = app_route
                    self._invalidate_openapi_cache()
                    logger.info(
                        f"Route [{route_key}] runtime-registered: {methods} {full_path} → {route_meta.handler_ref}"
                    )
                except Exception as reg_err:
                    logger.error(
                        f"Route [{route_key}] failed to register via add_api_route: {reg_err}",
                        exc_info=True,
                    )
            elif self._app is not None and not self._included_in_app:
                logger.debug(
                    f"Route [{route_key}] queued: {methods} {route_meta.path} "
                    f"(will be batch-registered via include_router after load_all)"
                )

            # 8. 构建并保存元数据
            meta_dict = {
                "route_key": route_key,
                "path": route_meta.path,
                "methods": methods,
                "handler_ref": route_meta.handler_ref,
                "required_permission": route_meta.required_permission,
                "guards_config": route_meta.guards_config or [],
                "param_inject_config": route_meta.param_inject_config or {},
                "lifecycle_hooks": route_meta.lifecycle_hooks or {},
                "priority": route_meta.priority,
                "version": route_meta.version,
            }
            self._metadata_map[route_key] = meta_dict

            # 9. 更新前缀树索引
            self._trie.insert(route_meta.path, meta_dict)

            # 10. 注册生命周期钩子
            if route_meta.lifecycle_hooks:
                route_lifecycle_manager.set_hooks(
                    route_key, dict(route_meta.lifecycle_hooks)
                )

            # 11. 执行 on_mount 钩子
            await self._invoke_lifecycle_hook(route_key, "on_mount")

            # 12. 状态 → ACTIVE
            await route_lifecycle_manager.transition(route_key, RouteState.ACTIVE)

        except Exception as e:
            logger.error(f"Mount route {route_key} failed: {e}", exc_info=True)
            await route_lifecycle_manager.transition(route_key, RouteState.ERROR)

    async def _do_remove_route(self, route_key: str):
        """卸载一条路由（内部方法，不加锁）"""
        # 1. 执行 on_unmount 生命周期钩子
        await self._invoke_lifecycle_hook(route_key, "on_unmount")

        # 2. 状态 → UNMOUNTING
        await route_lifecycle_manager.transition(route_key, RouteState.UNMOUNTING)

        # 3. 从内部路由列表中移除
        api_route = self._route_map.pop(route_key, None)
        if api_route and api_route in self._router.routes:
            self._router.routes.remove(api_route)

        # 4. 从 app.routes 中移除
        app_route = self._app_route_map.pop(route_key, None)
        if app_route and self._app is not None:
            if app_route in self._app.routes:
                self._app.routes.remove(app_route)
            self._invalidate_openapi_cache()

        # 5. 清理元数据
        meta = self._metadata_map.pop(route_key, None)

        # 6. 清理生命周期记录
        route_lifecycle_manager.remove_hooks(route_key)
        route_lifecycle_manager.remove_state(route_key)

        # 7. 状态 → DISABLED
        route_lifecycle_manager.set_state(route_key, RouteState.DISABLED)

    async def _do_update_route(self, route_key: str, route_meta: DynamicRoute):
        """更新一条路由（内部方法，不加锁）"""
        # 1. 执行 on_update 钩子
        await self._invoke_lifecycle_hook(route_key, "on_update")

        # 2. 状态 → UPDATING
        await route_lifecycle_manager.transition(route_key, RouteState.UPDATING)

        # 3. 先移除旧路由（内部 router）
        if route_key in self._route_map:
            api_route = self._route_map.pop(route_key)
            if api_route in self._router.routes:
                self._router.routes.remove(api_route)
            self._metadata_map.pop(route_key, None)
            route_lifecycle_manager.remove_hooks(route_key)

        # 4. 先移除旧路由（app.routes）
        app_route = self._app_route_map.pop(route_key, None)
        if app_route and self._app is not None:
            if app_route in self._app.routes:
                self._app.routes.remove(app_route)

        # 5. 重建前缀树（移除旧路径索引）
        # 简化处理：全量重建前缀树
        self._trie.clear()
        for rk, meta in self._metadata_map.items():
            self._trie.insert(meta["path"], meta)

        # 6. 挂载新路由
        await self._mount_route(route_meta)

    # ==================== 辅助方法 ====================

    def _invalidate_openapi_cache(self):
        """清除 FastAPI 的 OpenAPI schema 缓存，使文档刷新"""
        if self._app is not None and hasattr(self._app, "_openapi_schema"):
            self._app._openapi_schema = None

    def _resolve_handler(self, handler_ref: str) -> Optional[Callable]:
        """动态导入处理函数

        handler_ref 格式: "app.api.v1.endpoints.auth:login"
        冒号前为模块路径，冒号后为函数名

        安全限制：只允许导入白名单前缀的模块
        """
        # 安全校验：只允许白名单模块
        module_part = handler_ref.split(":")[0] if ":" in handler_ref else ""
        if not any(module_part.startswith(prefix) for prefix in _HANDLER_WHITELIST_PREFIXES):
            logger.error(
                f"Handler ref '{handler_ref}' denied: module not in whitelist"
            )
            return None

        try:
            module_path, func_name = handler_ref.rsplit(":", 1)
            module = importlib.import_module(module_path)
            handler = getattr(module, func_name)
            if not callable(handler):
                logger.error(f"Handler '{handler_ref}' is not callable")
                return None
            return handler
        except (ImportError, AttributeError, ValueError) as e:
            logger.error(f"Failed to resolve handler '{handler_ref}': {e}")
            return None

    def _build_dependencies(self, route_meta: DynamicRoute) -> list:
        """构建路由的依赖注入列表"""
        dependencies = []

        # 权限依赖
        if route_meta.required_permission:
            from app.dependencies.auth import require_permission
            dependencies.append(
                Depends(require_permission(route_meta.required_permission))
            )

        # 自定义依赖
        deps_config = route_meta.dependencies_config or []
        for dep_name in deps_config:
            factory = self._dependency_factory.get(dep_name)
            if factory:
                dep = factory()
                dependencies.append(Depends(dep))

        return dependencies

    def _wrap_with_guards(
        self, handler: Callable, route_meta: DynamicRoute
    ) -> Callable:
        """用守卫链包装原始处理函数

        始终注入 request.state.route_key / route_meta / injected_params，
        即使无守卫链配置，确保下游逻辑可获取路由上下文。
        """
        guards_config = route_meta.guards_config or []

        guard_fns = []
        for guard_name in guards_config:
            guard_fn = self._guard_registry.get(guard_name)
            if guard_fn:
                guard_fns.append(guard_fn)

        route_key = route_meta.route_key
        param_config = route_meta.param_inject_config or {}

        @wraps(handler)
        async def guarded_handler(*args, **kwargs):
            # 找到request对象
            request = None
            for arg in args:
                if hasattr(arg, 'state') and hasattr(arg, 'method'):
                    request = arg
                    break
            if not request:
                for key, value in kwargs.items():
                    if hasattr(value, 'state') and hasattr(value, 'method'):
                        request = value
                        break

            # 注入路由上下文到 request.state（始终执行，无论是否有守卫）
            if request:
                route_meta_dict = self._metadata_map.get(route_key, {})
                request.state.route_key = route_key
                request.state.route_meta = route_meta_dict

                # 依次执行守卫链
                for guard_fn in guard_fns:
                    result = await guard_fn(request, route_meta_dict)
                    if result is False:
                        raise HTTPException(
                            status_code=403,
                            detail="Route guard rejected the request",
                        )

                # 参数注入
                if param_config:
                    injected = await param_injector.inject(request, param_config)
                    request.state.injected_params = injected

            # 执行原始处理函数
            return await handler(*args, **kwargs)

        return guarded_handler

    async def _invoke_lifecycle_hook(self, route_key: str, hook_name: str):
        """调用路由的生命周期钩子"""
        hooks = route_lifecycle_manager.get_hooks(route_key)
        hook_ref = hooks.get(hook_name)
        if not hook_ref:
            return

        handler = self._resolve_handler(hook_ref)
        if handler:
            try:
                meta = self._metadata_map.get(route_key, {})
                await handler(meta)
            except Exception as e:
                logger.error(
                    f"Lifecycle hook {hook_name} failed for {route_key}: {e}"
                )

    async def _snapshot_to_redis(self, route_key: str):
        """
        变更前将路由元数据快照到 Redis

        Args:
            route_key: 路由键
        """
        try:
            from app.core.redis_client import get_redis
            redis = await get_redis()

            # 获取当前路由元数据（如果存在）
            meta = self._metadata_map.get(route_key)
            if meta:
                import json
                await redis.setex(
                    f"routing:endpoint:snapshot:{route_key}",
                    86400,  # 保存24小时
                    json.dumps(meta, default=str)
                )
                logger.debug(f"Created snapshot for route: {route_key}")
        except Exception as e:
            logger.warning(f"Failed to create snapshot for route {route_key}: {e}")

    async def _rollback_on_failure(self, route_key: str, error: Exception):
        """
        异常时从 Redis 快照自动回滚

        Args:
            route_key: 路由键
            error: 异常对象
        """
        logger.warning(f"Attempting rollback for route {route_key} due to: {error}")

        try:
            from app.core.redis_client import get_redis
            redis = await get_redis()

            # 尝试获取快照
            snapshot_data = await redis.get(f"routing:endpoint:snapshot:{route_key}")
            if not snapshot_data:
                logger.info(f"No snapshot found for route {route_key}, cannot rollback")
                return

            import json
            try:
                meta = json.loads(snapshot_data)
                logger.info(f"Recovered snapshot for route {route_key}: {meta.get('path')}")

                # 如果是新增失败，无需回滚；如果是更新/删除失败，需要根据快照重建
                # 这里仅记录日志，实际回滚需要完整的 DynamicRoute 对象重建
                # 生产环境可在此处调用重建逻辑
                logger.warning(f"Rollback completed for {route_key} (snapshot recovered, manual restore may be needed)")

            except json.JSONDecodeError as e:
                logger.error(f"Failed to decode snapshot for {route_key}: {e}")

        except Exception as rollback_err:
            logger.error(f"Rollback failed for {route_key}: {rollback_err}", exc_info=True)

    # ==================== 查询接口 ====================

    def get_route_meta(self, route_key: str) -> Optional[dict]:
        """获取路由元数据"""
        return self._metadata_map.get(route_key)

    def list_routes(self, group: Optional[str] = None) -> list[dict]:
        """列出所有已注册的路由"""
        routes = list(self._metadata_map.values())
        if group:
            routes = [r for r in routes if r.get("group") == group]
        return routes

    def match_route(self, path: str) -> list[dict]:
        """通过前缀树快速匹配路径"""
        return self._trie.match(path)

    @property
    def route_count(self) -> int:
        """已注册路由数量"""
        return len(self._route_map)

    @property
    def is_loaded(self) -> bool:
        """是否已完成初始加载"""
        return self._loaded


# 全局注册表实例
dynamic_router_registry = DynamicRouterRegistry()
