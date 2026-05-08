"""路由匹配引擎
支持路径匹配(精确/前缀/正则) + Header匹配(精确/存在性/通配符) + 权重路由选择
"""
import re
import json
import fnmatch
import random
import logging
from typing import Optional, List

from app.core.redis_client import get_redis
from app.core.database import AsyncSessionLocal
from app.models.routing_config import RoutingConfig

from sqlalchemy import select

logger = logging.getLogger(__name__)


class PathMatcher:
    """路径匹配器"""

    def __init__(self):
        self.exact_routes: dict[str, list[dict]] = {}
        self.prefix_routes: list[tuple[str, dict]] = []
        self.regex_routes: list[tuple[re.Pattern, dict]] = []

    def add_route(self, route_config: dict):
        """添加路由到匹配器"""
        match_cfg = route_config.get("match_config", {})
        path = match_cfg.get("path", "")
        path_type = match_cfg.get("path_type", "exact")

        if path_type == "exact":
            if path not in self.exact_routes:
                self.exact_routes[path] = []
            self.exact_routes[path].append(route_config)
        elif path_type == "prefix":
            self.prefix_routes.append((path, route_config))
            self.prefix_routes.sort(key=lambda x: len(x[0]), reverse=True)
        elif path_type == "regex":
            try:
                pattern = re.compile(path)
                self.regex_routes.append((pattern, route_config))
            except re.error as e:
                logger.warning(f"Invalid regex pattern '{path}': {e}")

    def clear(self):
        self.exact_routes.clear()
        self.prefix_routes.clear()
        self.regex_routes.clear()

    def match(self, request_path: str) -> list[dict]:
        """匹配请求路径，返回所有匹配的路由配置列表"""
        matched = []

        # 1. 精确匹配（最高优先级）
        if request_path in self.exact_routes:
            matched.extend(self.exact_routes[request_path])

        # 2. 前缀匹配
        for prefix, route_config in self.prefix_routes:
            if request_path.startswith(prefix):
                matched.append(route_config)

        # 3. 正则匹配
        for pattern, route_config in self.regex_routes:
            if pattern.match(request_path):
                matched.append(route_config)

        return matched


class HeaderMatcher:
    """Header匹配器"""

    @staticmethod
    def match(request_headers: dict, route_config: dict) -> bool:
        """检查请求Header是否匹配路由规则"""
        header_rules = route_config.get("match_config", {}).get("headers", [])
        if not header_rules:
            return True

        # 构建小写header索引
        headers_lower = {k.lower(): v for k, v in request_headers.items()}

        for rule in header_rules:
            header_name = rule.get("name", "").lower()
            expected_value = rule.get("value", "")
            match_type = rule.get("match_type", "exact")

            if header_name not in headers_lower:
                return False

            if match_type == "exists":
                continue

            actual_value = headers_lower[header_name]

            if match_type == "exact":
                if actual_value != expected_value:
                    return False
            elif match_type == "wildcard":
                if not fnmatch.fnmatch(actual_value, expected_value):
                    return False

        return True


class WeightedSelector:
    """权重选择器"""

    @staticmethod
    def select(routes: list[dict]) -> Optional[dict]:
        """根据权重选择路由"""
        if not routes:
            return None
        if len(routes) == 1:
            return routes[0]

        total_weight = sum(r.get("weight", 0) for r in routes)
        if total_weight <= 0:
            return routes[0]

        random_value = random.uniform(0, total_weight)
        cumulative = 0
        for route in routes:
            cumulative += route.get("weight", 0)
            if random_value <= cumulative:
                return route

        return routes[-1]


class RouteMatcher:
    """综合路由匹配引擎"""

    def __init__(self):
        self.path_matcher = PathMatcher()
        self.header_matcher = HeaderMatcher()
        self.weighted_selector = WeightedSelector()
        self._loaded = False

    async def ensure_loaded(self):
        """确保路由配置已加载"""
        if self._loaded:
            return
        await self.reload()

    async def reload(self):
        """从数据库重新加载所有启用的路由配置"""
        self.path_matcher.clear()

        def _parse_jsonb(value):
            """确保 JSONB 字段为 dict 类型（兼容 asyncpg 返回 str 的情况）"""
            if value is None:
                return {}
            if isinstance(value, str):
                try:
                    return json.loads(value)
                except (json.JSONDecodeError, TypeError):
                    return {}
            return value

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(RoutingConfig).where(RoutingConfig.enabled == True)
            )
            configs = result.scalars().all()

            for cfg in configs:
                route_dict = {
                    "id": cfg.id,
                    "route_id": cfg.route_id,
                    "name": cfg.name,
                    "match_config": _parse_jsonb(cfg.match_config),
                    "target_config": _parse_jsonb(cfg.target_config),
                    "weight": cfg.weight or 0,
                    "priority": cfg.priority or 0,
                    "enabled": cfg.enabled,
                }
                self.path_matcher.add_route(route_dict)

        self._loaded = True
        logger.info(f"RouteMatcher loaded {len(configs)} routes")

    async def match(self, request_path: str, request_headers: dict) -> Optional[dict]:
        """综合路由匹配

        流程: 路径匹配 → 优先级排序 → Header匹配 → 权重选择
        """
        await self.ensure_loaded()

        # 1. 路径匹配
        matched_routes = self.path_matcher.match(request_path)
        if not matched_routes:
            return None

        # 2. 按优先级降序排序
        matched_routes.sort(key=lambda x: x.get("priority", 0), reverse=True)

        # 3. Header匹配过滤
        matched_routes = [
            route for route in matched_routes
            if self.header_matcher.match(request_headers, route)
        ]

        if not matched_routes:
            return None

        # 4. 单条直接返回，多条按权重选择
        if len(matched_routes) == 1:
            return matched_routes[0]

        return self.weighted_selector.select(matched_routes)


# 全局路由匹配器实例
route_matcher = RouteMatcher()
