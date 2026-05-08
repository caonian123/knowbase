"""动态路由管理 API
提供路由的 CRUD、热更新、批量操作、运行时状态查询等接口
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func as sa_func
from typing import List, Optional

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.dynamic_route import DynamicRoute
from app.core.dynamic_router_registry import dynamic_router_registry
from app.core.route_lifecycle import route_lifecycle_manager, RouteState
from app.schemas.dynamic_route import (
    DynamicRouteCreate,
    DynamicRouteUpdate,
    DynamicRouteResponse,
    DynamicRouteBatchImport,
)
from app.schemas.response import success

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


def _to_response(route: DynamicRoute, include_runtime: bool = True) -> dict:
    """将 ORM 对象转为响应字典（含运行时状态）"""
    result = {
        "id": route.id,
        "route_key": route.route_key,
        "path": route.path,
        "methods": route.methods,
        "handler_ref": route.handler_ref,
        "group": route.group,
        "tags": route.tags,
        "required_permission": route.required_permission,
        "dependencies_config": route.dependencies_config,
        "guards_config": route.guards_config,
        "param_inject_config": route.param_inject_config,
        "lifecycle_hooks": route.lifecycle_hooks,
        "enabled": route.enabled,
        "priority": route.priority,
        "version": route.version,
        "description": route.description,
        "created_at": route.created_at,
        "updated_at": route.updated_at,
    }
    if include_runtime:
        result["is_mounted"] = route.route_key in dynamic_router_registry._route_map
        result["state"] = route_lifecycle_manager.get_state(route.route_key).value
    return result


# ==================== CRUD ====================


@router.get("/dynamic-routes", response_model=List[DynamicRouteResponse])
async def list_dynamic_routes(
    group: Optional[str] = None,
    enabled: Optional[bool] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """查询动态路由列表"""
    query = select(DynamicRoute)
    if group:
        query = query.where(DynamicRoute.group == group)
    if enabled is not None:
        query = query.where(DynamicRoute.enabled == enabled)
    query = query.offset(skip).limit(limit).order_by(DynamicRoute.priority.desc())
    result = await db.execute(query)
    routes = result.scalars().all()
    return [_to_response(r) for r in routes]


@router.get("/dynamic-routes/{route_key}")
async def get_dynamic_route(
    route_key: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """查询单条动态路由详情"""
    result = await db.execute(
        select(DynamicRoute).where(DynamicRoute.route_key == route_key)
    )
    route = result.scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=404, detail="路由不存在")
    return _to_response(route)


@router.post("/dynamic-routes")
async def create_dynamic_route(
    data: DynamicRouteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建动态路由并立即挂载"""
    # 检查 route_key 唯一性
    existing = await db.execute(
        select(DynamicRoute).where(DynamicRoute.route_key == data.route_key)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="路由键已存在")

    # 持久化
    route = DynamicRoute(**data.model_dump())
    db.add(route)
    await db.commit()
    await db.refresh(route)

    # 运行时挂载
    if route.enabled:
        try:
            await dynamic_router_registry.add_route(route)
        except Exception as e:
            logger.error(f"Failed to mount route {route.route_key}: {e}")
            # 回滚数据库中的 enabled 状态
            route.enabled = False
            await db.commit()
            return success(
                message="路由已创建但挂载失败，已自动禁用",
                data={"route_key": route.route_key, "error": str(e)},
            )

    return success(
        message="动态路由已创建并挂载",
        data={"route_key": route.route_key, "version": route.version},
    )


@router.put("/dynamic-routes/{route_key}")
async def update_dynamic_route(
    route_key: str,
    data: DynamicRouteUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新动态路由（热更新）"""
    result = await db.execute(
        select(DynamicRoute).where(DynamicRoute.route_key == route_key)
    )
    route = result.scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=404, detail="路由不存在")

    # 乐观锁检查
    if data.version is not None and data.version != route.version:
        raise HTTPException(status_code=409, detail="路由版本冲突，请刷新后重试")

    # 更新字段
    update_data = data.model_dump(exclude_unset=True)
    version_pop = update_data.pop("version", None)  # version 不通过 setattr 更新
    for key, value in update_data.items():
        if hasattr(route, key):
            setattr(route, key, value)
    route.version += 1
    await db.commit()
    await db.refresh(route)

    # 运行时热更新
    if route.enabled:
        try:
            await dynamic_router_registry.update_route(route_key, route)
        except Exception as e:
            logger.error(f"Failed to update route {route_key}: {e}")
            return success(
                message="路由数据库已更新但运行时挂载失败",
                data={"route_key": route_key, "error": str(e)},
            )
    else:
        # 已禁用 → 从运行时卸载
        await dynamic_router_registry.remove_route(route_key)

    return success(
        message="动态路由已更新",
        data={"route_key": route_key, "version": route.version},
    )


@router.delete("/dynamic-routes/{route_key}")
async def delete_dynamic_route(
    route_key: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除动态路由"""
    result = await db.execute(
        select(DynamicRoute).where(DynamicRoute.route_key == route_key)
    )
    route = result.scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=404, detail="路由不存在")

    await db.delete(route)
    await db.commit()

    # 运行时卸载
    await dynamic_router_registry.remove_route(route_key)

    return success(message="动态路由已删除")


# ==================== 批量操作 ====================


@router.post("/dynamic-routes/batch-import")
async def batch_import_routes(
    data: DynamicRouteBatchImport,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """批量导入动态路由"""
    created = 0
    skipped = 0
    errors = []

    for item in data.routes:
        try:
            existing = await db.execute(
                select(DynamicRoute).where(DynamicRoute.route_key == item.route_key)
            )
            if existing.scalar_one_or_none():
                if data.overwrite:
                    # 覆盖模式：删除旧的，创建新的
                    await db.execute(
                        DynamicRoute.__table__.delete().where(
                            DynamicRoute.route_key == item.route_key
                        )
                    )
                    await dynamic_router_registry.remove_route(item.route_key)
                else:
                    skipped += 1
                    continue

            route = DynamicRoute(**item.model_dump())
            db.add(route)
            created += 1

        except Exception as e:
            errors.append({"route_key": item.route_key, "error": str(e)})

    await db.commit()

    # 批量挂载新创建的路由
    for item in data.routes:
        if data.overwrite or not skipped:
            result = await db.execute(
                select(DynamicRoute).where(DynamicRoute.route_key == item.route_key)
            )
            route = result.scalar_one_or_none()
            if route and route.enabled:
                try:
                    await dynamic_router_registry.add_route(route)
                except Exception as e:
                    errors.append({
                        "route_key": item.route_key,
                        "mount_error": str(e),
                    })

    return success(
        message="批量导入完成",
        data={"created": created, "skipped": skipped, "errors": errors},
    )


# ==================== 运行时操作 ====================


@router.post("/dynamic-routes/{route_key}/toggle")
async def toggle_dynamic_route(
    route_key: str,
    enabled: bool = Query(..., description="启用/禁用"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """启用/禁用路由"""
    result = await db.execute(
        select(DynamicRoute).where(DynamicRoute.route_key == route_key)
    )
    route = result.scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=404, detail="路由不存在")

    route.enabled = enabled
    route.version += 1
    await db.commit()

    if enabled:
        try:
            await dynamic_router_registry.add_route(route)
        except Exception as e:
            logger.error(f"Failed to mount route {route_key}: {e}")
            return success(message=f"路由已启用但挂载失败: {e}")
    else:
        await dynamic_router_registry.remove_route(route_key)

    return success(message=f"路由已{'启用' if enabled else '禁用'}")


@router.post("/dynamic-routes/reload")
async def reload_all_routes(
    current_user: User = Depends(get_current_active_user),
):
    """全量重新加载所有路由（丢弃当前路由表，从数据库重建）"""
    await dynamic_router_registry.reload()
    return success(
        message="所有路由已全量重新加载",
        data={"route_count": dynamic_router_registry.route_count},
    )


@router.post("/dynamic-routes/discard")
async def discard_all_routes(
    current_user: User = Depends(get_current_active_user),
):
    """彻底丢弃当前路由表（紧急维护用）"""
    await dynamic_router_registry.discard_all()
    return success(message="所有路由已丢弃")


# ==================== 状态查询 ====================


@router.get("/dynamic-routes-stats/overview")
async def get_routes_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """路由全局概览（总数/已挂载/各状态统计）"""
    # 数据库统计
    total_result = await db.execute(
        select(sa_func.count(DynamicRoute.id))
    )
    total = total_result.scalar() or 0

    enabled_result = await db.execute(
        select(sa_func.count(DynamicRoute.id)).where(DynamicRoute.enabled == True)
    )
    enabled = enabled_result.scalar() or 0

    # 运行时统计
    mounted = dynamic_router_registry.route_count
    all_states = route_lifecycle_manager.all_states()

    state_counts = {}
    for state_val in all_states.values():
        state_counts[state_val] = state_counts.get(state_val, 0) + 1

    return success(data={
        "db_total": total,
        "db_enabled": enabled,
        "db_disabled": total - enabled,
        "runtime_mounted": mounted,
        "runtime_states": state_counts,
    })


@router.get("/dynamic-routes-stats/states")
async def get_routes_states(
    current_user: User = Depends(get_current_active_user),
):
    """查询所有路由的运行时状态"""
    all_states = route_lifecycle_manager.all_states()
    return success(data=all_states)


# ==================== 前缀树匹配测试 ====================


@router.get("/dynamic-routes-match/test")
async def test_route_match(
    path: str = Query(..., description="测试路径"),
    current_user: User = Depends(get_current_active_user),
):
    """测试前缀树路由匹配"""
    matched = dynamic_router_registry.match_route(path)
    return success(data={
        "path": path,
        "matched_count": len(matched),
        "matched_routes": [
            {"route_key": m.get("route_key"), "path": m.get("path")}
            for m in matched
        ],
    })
