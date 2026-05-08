"""
路由生命周期钩子模块
提供默认的路由挂载、卸载、更新和异常处理钩子函数
"""
from .routing_hooks import (
    on_mount_default,
    on_unmount_cleanup,
    on_update_refresh_cache,
    on_error_alert,
    default_lifecycle_hooks,
)

__all__ = [
    "on_mount_default",
    "on_unmount_cleanup",
    "on_update_refresh_cache",
    "on_error_alert",
    "default_lifecycle_hooks",
]
