"""网关管理接口 - 动态路由/节点/灰度发布/服务配置管理"""
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.routing_config import RoutingConfig
from app.models.service_node import ServiceNode
from app.models.canary_release import CanaryRelease
from app.models.service_config import ServiceConfig
from app.schemas.gateway import (
    RoutingConfigCreate, RoutingConfigUpdate, RoutingConfigResponse,
    ServiceNodeCreate, ServiceNodeUpdate, ServiceNodeResponse,
    CanaryReleaseCreate, CanaryReleaseResponse,
    ServiceConfigCreate, ServiceConfigUpdate, ServiceConfigResponse,
)
from app.schemas.response import success
from app.core.redis_client import get_redis
from app.core.route_matcher import route_matcher
from app.services.canary_service import CanaryService
from app.services.service_discovery import ServiceDiscovery, HealthChecker
from app.services.config_watcher import ConfigWatcher

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


def _parse_jsonb(value, default=None):
    if value is None:
        return default if default is not None else {}
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return default if default is not None else {}
    return value


def _routing_to_response(config: RoutingConfig) -> dict:
    return {
        "id": config.id,
        "route_id": config.route_id,
        "name": config.name,
        "description": config.description,
        "match_config": _parse_jsonb(config.match_config),
        "target_config": _parse_jsonb(config.target_config),
        "weight": config.weight,
        "priority": config.priority,
        "enabled": config.enabled,
        "created_at": config.created_at,
        "updated_at": config.updated_at,
    }


def _node_to_response(node: ServiceNode) -> dict:
    return {
        "id": node.id,
        "node_id": node.node_id,
        "service_name": node.service_name,
        "address": node.address,
        "weight": node.weight,
        "is_healthy": node.is_healthy,
        "is_enabled": node.is_enabled,
        "health_check_config": _parse_jsonb(node.health_check_config),
        "exclusion_rules": _parse_jsonb(node.exclusion_rules, default=[]),
        "last_health_check": node.last_health_check,
        "created_at": node.created_at,
        "updated_at": node.updated_at,
    }


def _canary_to_response(release: CanaryRelease) -> dict:
    return {
        "id": release.id,
        "release_id": release.release_id,
        "service_name": release.service_name,
        "config": _parse_jsonb(release.config),
        "status": release.status,
        "current_stage": release.current_stage,
        "started_at": release.started_at,
        "completed_at": release.completed_at,
        "created_by": release.created_by,
        "created_at": release.created_at,
        "updated_at": release.updated_at,
    }


def _service_config_to_response(config: ServiceConfig) -> dict:
    return {
        "id": config.id,
        "service_name": config.service_name,
        "load_balancer_strategy": config.load_balancer_strategy,
        "failover_config": _parse_jsonb(config.failover_config),
        "created_at": config.created_at,
        "updated_at": config.updated_at,
    }


# ==================== 路由配置 ====================

@router.get("/routing/configs", response_model=List[RoutingConfigResponse])
async def list_routing_configs(
    service_name: Optional[str] = None,
    enabled: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取路由配置列表"""
    query = select(RoutingConfig)
    if service_name:
        query = query.where(RoutingConfig.target_config["service"].astext == service_name)
    if enabled is not None:
        query = query.where(RoutingConfig.enabled == enabled)
    query = query.offset(skip).limit(limit).order_by(RoutingConfig.priority.desc())
    result = await db.execute(query)
    return [_routing_to_response(c) for c in result.scalars().all()]


@router.post("/routing/configs", response_model=RoutingConfigResponse)
async def create_routing_config(
    data: RoutingConfigCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建路由配置"""
    existing = await db.execute(
        select(RoutingConfig).where(RoutingConfig.route_id == data.route_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="路由ID已存在")

    config = RoutingConfig(**data.model_dump())
    db.add(config)
    await db.commit()
    await db.refresh(config)

    await route_matcher.reload()
    await ConfigWatcher.publish_update("routing", f"route:{data.route_id}", "update")

    return _routing_to_response(config)


@router.put("/routing/configs/{route_id}", response_model=RoutingConfigResponse)
async def update_routing_config(
    route_id: str,
    data: RoutingConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新路由配置"""
    result = await db.execute(select(RoutingConfig).where(RoutingConfig.route_id == route_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="路由配置不存在")

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(config, key, value)
    await db.commit()
    await db.refresh(config)

    await route_matcher.reload()
    await ConfigWatcher.publish_update("routing", f"route:{route_id}", "update")

    return _routing_to_response(config)


@router.delete("/routing/configs/{route_id}")
async def delete_routing_config(
    route_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除路由配置"""
    result = await db.execute(select(RoutingConfig).where(RoutingConfig.route_id == route_id))
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="路由配置不存在")

    await db.delete(config)
    await db.commit()

    await route_matcher.reload()
    await ConfigWatcher.publish_update("routing", f"route:{route_id}", "delete")

    return success(message="路由配置已删除")


# ==================== 服务节点 ====================

@router.get("/routing/nodes", response_model=List[ServiceNodeResponse])
async def list_service_nodes(
    service_name: Optional[str] = None,
    is_healthy: Optional[bool] = None,
    is_enabled: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取服务节点列表"""
    query = select(ServiceNode)
    if service_name:
        query = query.where(ServiceNode.service_name == service_name)
    if is_healthy is not None:
        query = query.where(ServiceNode.is_healthy == is_healthy)
    if is_enabled is not None:
        query = query.where(ServiceNode.is_enabled == is_enabled)
    query = query.offset(skip).limit(limit).order_by(ServiceNode.id.desc())
    result = await db.execute(query)
    return [_node_to_response(n) for n in result.scalars().all()]


@router.post("/routing/nodes", response_model=ServiceNodeResponse)
async def create_service_node(
    data: ServiceNodeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """注册服务节点"""
    existing = await db.execute(
        select(ServiceNode).where(ServiceNode.node_id == data.node_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="节点ID已存在")

    node = ServiceNode(
        node_id=data.node_id,
        service_name=data.service_name,
        address=data.address,
        weight=data.weight,
        is_enabled=data.is_enabled,
        health_check_config=data.health_check_config,
        exclusion_rules=data.exclusion_rules,
    )
    db.add(node)
    await db.commit()
    await db.refresh(node)

    await ServiceDiscovery.invalidate_pool_cache(data.service_name)
    await ConfigWatcher.publish_update("routing", f"node:{data.node_id}", "update")

    return _node_to_response(node)


@router.put("/routing/nodes/{node_id}", response_model=ServiceNodeResponse)
async def update_service_node(
    node_id: str,
    data: ServiceNodeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新服务节点"""
    result = await db.execute(select(ServiceNode).where(ServiceNode.node_id == node_id))
    node = result.scalar_one_or_none()
    if not node:
        raise HTTPException(status_code=404, detail="节点不存在")

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(node, key, value)
    await db.commit()
    await db.refresh(node)

    await ServiceDiscovery.invalidate_pool_cache(node.service_name)
    await ConfigWatcher.publish_update("routing", f"node:{node_id}", "update")

    return _node_to_response(node)


@router.post("/routing/nodes/{node_id}/toggle")
async def toggle_service_node(
    node_id: str,
    enabled: bool = Query(..., description="启用/禁用"),
    reason: Optional[str] = Query(None, description="原因"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """启用/禁用服务节点"""
    result = await db.execute(select(ServiceNode).where(ServiceNode.node_id == node_id))
    node = result.scalar_one_or_none()
    if not node:
        raise HTTPException(status_code=404, detail="节点不存在")

    node.is_enabled = enabled
    await db.commit()

    await ServiceDiscovery.invalidate_pool_cache(node.service_name)
    await ConfigWatcher.publish_update("routing", f"node:{node_id}", "update")

    return success(message=f"节点已{'启用' if enabled else '禁用'}")


@router.delete("/routing/nodes/{node_id}")
async def delete_service_node(
    node_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除服务节点"""
    result = await db.execute(select(ServiceNode).where(ServiceNode.node_id == node_id))
    node = result.scalar_one_or_none()
    if not node:
        raise HTTPException(status_code=404, detail="节点不存在")

    service_name = node.service_name
    await db.delete(node)
    await db.commit()

    await ServiceDiscovery.invalidate_pool_cache(service_name)
    await ConfigWatcher.publish_update("routing", f"node:{node_id}", "delete")

    return success(message="服务节点已删除")


@router.get("/routing/nodes/health")
async def get_nodes_health(
    service_name: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
):
    """查询节点健康状态"""
    nodes = await ServiceDiscovery.get_healthy_nodes(service_name or "")
    return {"total": len(nodes), "items": nodes}


# ==================== 灰度发布 ====================

@router.get("/routing/canary", response_model=List[CanaryReleaseResponse])
async def list_canary_releases(
    service_name: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取灰度发布列表"""
    query = select(CanaryRelease)
    if service_name:
        query = query.where(CanaryRelease.service_name == service_name)
    if status:
        query = query.where(CanaryRelease.status == status)
    query = query.offset(skip).limit(limit).order_by(CanaryRelease.id.desc())
    result = await db.execute(query)
    return [_canary_to_response(r) for r in result.scalars().all()]


@router.post("/routing/canary", response_model=CanaryReleaseResponse)
async def create_canary_release(
    data: CanaryReleaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建灰度发布"""
    canary_service = CanaryService(db)
    release = await canary_service.create_release(
        release_id=data.release_id,
        service_name=data.service_name,
        config=data.config,
        created_by=current_user.id if hasattr(current_user, 'id') else None,
    )
    return _canary_to_response(release)


@router.get("/routing/canary/{release_id}", response_model=CanaryReleaseResponse)
async def get_canary_release(
    release_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """查询灰度发布状态"""
    result = await db.execute(
        select(CanaryRelease).where(CanaryRelease.release_id == release_id)
    )
    release = result.scalar_one_or_none()
    if not release:
        raise HTTPException(status_code=404, detail="灰度发布不存在")
    return _canary_to_response(release)


@router.post("/routing/canary/{release_id}/start")
async def start_canary_release(
    release_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """开始灰度发布"""
    canary_service = CanaryService(db)
    release = await canary_service.start_release(release_id)
    return success(message="灰度发布已开始", data={"status": release.status, "current_stage": release.current_stage})


@router.post("/routing/canary/{release_id}/pause")
async def pause_canary_release(
    release_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """暂停灰度发布"""
    canary_service = CanaryService(db)
    release = await canary_service.pause_release(release_id)
    return success(message="灰度发布已暂停", data={"status": release.status})


@router.post("/routing/canary/{release_id}/resume")
async def resume_canary_release(
    release_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """恢复灰度发布"""
    canary_service = CanaryService(db)
    release = await canary_service.resume_release(release_id)
    return success(message="灰度发布已恢复", data={"status": release.status})


@router.post("/routing/canary/{release_id}/advance")
async def advance_canary_release(
    release_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """推进到下一阶段"""
    canary_service = CanaryService(db)
    release = await canary_service.advance_stage(release_id)
    return success(message="灰度发布已推进", data={"status": release.status, "current_stage": release.current_stage})


@router.post("/routing/canary/{release_id}/complete")
async def complete_canary_release(
    release_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """完成灰度发布"""
    canary_service = CanaryService(db)
    release = await canary_service.complete_release(release_id)
    return success(message="灰度发布已完成", data={"status": release.status})


@router.post("/routing/canary/{release_id}/rollback")
async def rollback_canary_release(
    release_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """回滚灰度发布"""
    canary_service = CanaryService(db)
    release = await canary_service.rollback_release(release_id)
    return success(message="灰度发布已回滚", data={"status": release.status})


# ==================== 服务配置 ====================

@router.get("/routing/services", response_model=List[ServiceConfigResponse])
async def list_service_configs(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取服务配置列表"""
    result = await db.execute(
        select(ServiceConfig).offset(skip).limit(limit).order_by(ServiceConfig.id.desc())
    )
    return [_service_config_to_response(c) for c in result.scalars().all()]


@router.post("/routing/services", response_model=ServiceConfigResponse)
async def create_service_config(
    data: ServiceConfigCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建服务配置"""
    existing = await db.execute(
        select(ServiceConfig).where(ServiceConfig.service_name == data.service_name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="服务配置已存在")

    config = ServiceConfig(**data.model_dump())
    db.add(config)
    await db.commit()
    await db.refresh(config)
    return _service_config_to_response(config)


@router.put("/routing/services/{service_name}", response_model=ServiceConfigResponse)
async def update_service_config(
    service_name: str,
    data: ServiceConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """更新服务配置"""
    result = await db.execute(
        select(ServiceConfig).where(ServiceConfig.service_name == service_name)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="服务配置不存在")

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(config, key, value)
    await db.commit()
    await db.refresh(config)

    await ConfigWatcher.publish_update("routing", f"service:{service_name}", "update")
    return _service_config_to_response(config)


@router.delete("/routing/services/{service_name}")
async def delete_service_config(
    service_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除服务配置"""
    result = await db.execute(
        select(ServiceConfig).where(ServiceConfig.service_name == service_name)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="服务配置不存在")

    await db.delete(config)
    await db.commit()
    return success(message="服务配置已删除")
