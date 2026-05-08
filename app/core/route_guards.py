"""路由守卫系统
提供权限校验、限流、IP 过滤、维护模式等可组合的守卫链
"""
import logging
from typing import Optional

from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)


async def permission_guard(request: Request, route_meta: dict) -> bool:
    """权限守卫

    根据路由元数据中的 required_permission 校验当前用户权限
    优先从 request.state 读取中间件注入的用户信息
    """
    required_perm = route_meta.get("required_permission")
    if not required_perm:
        return True

    # 从 EnhancedAuthMiddleware 注入的 request.state 中获取认证信息
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    # admin 角色拥有所有权限
    roles = getattr(request.state, "roles", [])
    if "admin" in roles:
        return True

    # 检查权限列表（中间件已注入 permissions 到 request.state）
    user_permissions = getattr(request.state, "permissions", []) or []
    for p in user_permissions:
        if p == required_perm:
            return True
        # 通配符匹配: gateway:* 匹配 gateway:admin
        if p.endswith(':*') and required_perm.startswith(p[:-1]):
            return True
        if p == '*':
            return True

    raise HTTPException(
        status_code=403,
        detail=f"Permission denied: requires '{required_perm}'"
    )


async def rate_limit_guard(request: Request, route_meta: dict) -> bool:
    """限流守卫

    根据路由元数据中的 rate_limit 配置进行请求频率控制
    rate_limit 格式: {"limit": 100, "window": 60, "key": "ip"}
    """
    rate_config = route_meta.get("rate_limit")
    if not rate_config:
        return True

    from app.core.redis_client import get_redis

    limit = rate_config.get("limit", 100)
    window = rate_config.get("window", 60)
    key_type = rate_config.get("key", "ip")

    # 构建限流键
    route_key = route_meta.get("route_key", "unknown")
    if key_type == "ip":
        client_ip = getattr(request.state, "client_ip", None)
        if not client_ip and request.client:
            client_ip = request.client.host
        rate_key = f"route_rate:{route_key}:{client_ip}"
    elif key_type == "user":
        user_id = getattr(request.state, "user_id", "anonymous")
        rate_key = f"route_rate:{route_key}:{user_id}"
    else:
        rate_key = f"route_rate:{route_key}:global"

    redis = await get_redis()
    current = await redis.incr(rate_key)
    if current == 1:
        await redis.expire(rate_key, window)

    if current > limit:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded: {limit} requests per {window}s"
        )

    return True


async def ip_filter_guard(request: Request, route_meta: dict) -> bool:
    """IP 过滤守卫

    根据路由元数据中的 ip_filter 配置进行访问控制
    ip_filter 格式: {"blacklist": ["1.2.3.4"], "whitelist": ["10.0.0.0/8"]}
    """
    ip_config = route_meta.get("ip_filter")
    if not ip_config:
        return True

    client_ip = getattr(request.state, "client_ip", None)
    if not client_ip and request.client:
        client_ip = request.client.host

    # 黑名单检查
    blacklist = ip_config.get("blacklist", [])
    if blacklist and client_ip in blacklist:
        raise HTTPException(status_code=403, detail="IP is blacklisted")

    # 白名单检查
    whitelist = ip_config.get("whitelist", [])
    if whitelist and client_ip not in whitelist:
        raise HTTPException(status_code=403, detail="IP not in whitelist")

    return True


async def maintenance_guard(request: Request, route_meta: dict) -> bool:
    """维护模式守卫

    当路由元数据标记 maintenance_mode=True 时返回 503
    """
    if route_meta.get("maintenance_mode"):
        raise HTTPException(
            status_code=503,
            detail="This route is currently under maintenance"
        )
    return True
