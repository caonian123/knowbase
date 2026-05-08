"""
路由生命周期钩子实现
提供默认的 on_mount, on_unmount, on_update, on_error 钩子
"""
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


async def on_mount_default(route_meta: Dict[str, Any]) -> None:
    """
    路由挂载后的默认处理钩子

    Args:
        route_meta: 路由元数据字典
    """
    route_key = route_meta.get("route_key", "unknown")
    logger.info(f"Route mounted: {route_key}")


async def on_unmount_cleanup(route_meta: Dict[str, Any]) -> None:
    """
    路由卸载后的清理钩子

    Args:
        route_meta: 路由元数据字典
    """
    route_key = route_meta.get("route_key", "unknown")
    logger.info(f"Route unmounted: {route_key}")


async def on_update_refresh_cache(route_meta: Dict[str, Any]) -> None:
    """
    路由更新后刷新缓存钩子

    Args:
        route_meta: 路由元数据字典
    """
    route_key = route_meta.get("route_key", "unknown")
    logger.info(f"Route updated, refreshing cache: {route_key}")

    try:
        from app.core.redis_client import get_redis
        redis = await get_redis()
        # 清除相关缓存
        await redis.delete(f"routing:endpoint:{route_key}")
        await redis.delete(f"routing:config:{route_key}")
    except Exception as e:
        logger.warning(f"Failed to refresh cache for route {route_key}: {e}")


async def on_error_alert(route_meta: Dict[str, Any]) -> None:
    """
    路由异常时告警钩子

    Args:
        route_meta: 路由元数据字典
    """
    route_key = route_meta.get("route_key", "unknown")
    error = route_meta.get("error", "unknown error")
    logger.error(f"Route error: {route_key} - {error}")


# 默认生命周期钩子配置
default_lifecycle_hooks: Dict[str, Any] = {
    "on_mount": on_mount_default,
    "on_unmount": on_unmount_cleanup,
    "on_update": on_update_refresh_cache,
    "on_error": on_error_alert,
}
