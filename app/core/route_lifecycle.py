"""路由生命周期管理器
定义路由的完整生命周期：创建 → 挂载 → 活跃 → 卸载 → 销毁
"""
import logging
from typing import Callable, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class RouteState(str, Enum):
    """路由状态枚举"""
    PENDING = "pending"         # 已创建，等待挂载
    MOUNTING = "mounting"       # 正在挂载中
    ACTIVE = "active"           # 活跃状态，正常接收请求
    UPDATING = "updating"       # 正在更新中
    UNMOUNTING = "unmounting"   # 正在卸载中
    DISABLED = "disabled"       # 已禁用
    ERROR = "error"             # 异常状态


class RouteLifecycleManager:
    """路由生命周期管理器

    管理每条路由的状态变迁，校验合法性，通知监听器
    """

    # 合法状态变迁映射
    VALID_TRANSITIONS = {
        RouteState.PENDING: [RouteState.MOUNTING],
        RouteState.MOUNTING: [RouteState.ACTIVE, RouteState.ERROR],
        RouteState.ACTIVE: [RouteState.UPDATING, RouteState.UNMOUNTING, RouteState.DISABLED],
        RouteState.UPDATING: [RouteState.ACTIVE, RouteState.ERROR],
        RouteState.UNMOUNTING: [RouteState.PENDING, RouteState.DISABLED],
        RouteState.DISABLED: [RouteState.MOUNTING],
        RouteState.ERROR: [RouteState.UNMOUNTING, RouteState.MOUNTING],
    }

    def __init__(self):
        # route_key → RouteState
        self._states: dict[str, RouteState] = {}
        # route_key → {hook_name: hook_ref（字符串引用）}
        self._hooks: dict[str, dict[str, str]] = {}
        # 状态变迁监听器列表
        self._state_listeners: list[Callable] = []

    def register_state_listener(self, listener: Callable):
        """注册状态变迁监听器

        Args:
            listener: 异步回调，签名 async (route_key, old_state, new_state) -> None
        """
        self._state_listeners.append(listener)

    def get_state(self, route_key: str) -> RouteState:
        """获取路由当前状态"""
        return self._states.get(route_key, RouteState.PENDING)

    async def transition(self, route_key: str, new_state: RouteState):
        """执行状态变迁

        校验合法性后更新状态，并通知所有监听器
        """
        old_state = self._states.get(route_key, RouteState.PENDING)

        allowed = self.VALID_TRANSITIONS.get(old_state, [])
        if new_state not in allowed:
            logger.warning(
                f"Invalid state transition for {route_key}: "
                f"{old_state} → {new_state}"
            )
            return

        self._states[route_key] = new_state
        logger.debug(f"Route {route_key} state: {old_state} → {new_state}")

        # 通知监听器
        for listener in self._state_listeners:
            try:
                await listener(route_key, old_state, new_state)
            except Exception as e:
                logger.error(f"State listener error for {route_key}: {e}")

    def set_state(self, route_key: str, state: RouteState):
        """直接设置状态（不触发监听器，用于初始化场景）"""
        self._states[route_key] = state

    def remove_state(self, route_key: str):
        """移除路由状态记录"""
        self._states.pop(route_key, None)

    def set_hooks(self, route_key: str, hooks: dict[str, str]):
        """设置路由的生命周期钩子

        hooks 示例:
        {
            "on_mount": "app.hooks.routing_hooks:on_mount_default",
            "on_unmount": "app.hooks.routing_hooks:on_unmount_cleanup",
            "on_update": "app.hooks.routing_hooks:on_update_refresh_cache",
            "on_error": "app.hooks.routing_hooks:on_error_alert"
        }
        """
        self._hooks[route_key] = hooks

    def get_hooks(self, route_key: str) -> dict[str, str]:
        """获取路由的钩子配置"""
        return self._hooks.get(route_key, {})

    def remove_hooks(self, route_key: str):
        """移除路由的钩子记录"""
        self._hooks.pop(route_key, None)

    def all_states(self) -> dict[str, str]:
        """返回所有路由的状态快照"""
        return {k: v.value for k, v in self._states.items()}


# 全局生命周期管理器实例
route_lifecycle_manager = RouteLifecycleManager()
