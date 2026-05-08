"""前缀树路由匹配器
替代 PathMatcher 的线性扫描，实现 O(k) 路径匹配（k 为路径段数）
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class RouteTrieNode:
    """前缀树节点"""

    __slots__ = ("children", "wildcard", "routes")

    def __init__(self):
        # 静态路径段 → 子节点
        self.children: dict[str, "RouteTrieNode"] = {}
        # 通配符路径参数子节点（{param}）
        self.wildcard: Optional["RouteTrieNode"] = None
        # 以此节点为终点的路由配置列表
        self.routes: list[dict] = []


class RouteTrie:
    """前缀树路由匹配器

    支持精确路径段和路径参数 {param} 两种匹配模式。
    匹配复杂度为 O(k)，k 为请求路径的段数，与路由总数无关。
    """

    def __init__(self):
        self.root = RouteTrieNode()
        # 独立存储正则路由（正则无法用前缀树表达）
        self.regex_routes: list[tuple[re.Pattern, dict]] = []

    def insert(self, path: str, route_config: dict):
        """插入路径到前缀树

        Args:
            path: 路由路径，如 /auth/login 或 /users/{user_id}
            route_config: 路由配置字典
        """
        segments = self._split_path(path)

        # 纯正则路由直接存入 regex_routes
        if len(segments) == 1 and segments[0].startswith("regex:"):
            pattern_str = segments[0][6:]
            try:
                pattern = re.compile(pattern_str)
                self.regex_routes.append((pattern, route_config))
            except re.error as e:
                logger.warning(f"Invalid regex pattern '{pattern_str}': {e}")
            return

        node = self.root
        for segment in segments:
            if segment.startswith("{") and segment.endswith("}"):
                # 路径参数段 → 通配符节点
                if node.wildcard is None:
                    node.wildcard = RouteTrieNode()
                node = node.wildcard
            else:
                # 静态段 → children
                if segment not in node.children:
                    node.children[segment] = RouteTrieNode()
                node = node.children[segment]

        node.routes.append(route_config)

    def match(self, path: str) -> list[dict]:
        """匹配请求路径，返回所有匹配的路由配置

        Args:
            path: 请求路径

        Returns:
            匹配的路由配置列表（静态优先于通配符）
        """
        segments = self._split_path(path)
        matched = []

        # 1. 前缀树匹配（静态优先）
        self._match_trie(self.root, segments, 0, matched)

        # 2. 正则路由匹配
        for pattern, route_config in self.regex_routes:
            if pattern.match(path):
                matched.append(route_config)

        return matched

    def _match_trie(
        self,
        node: RouteTrieNode,
        segments: list[str],
        index: int,
        matched: list[dict],
    ):
        """递归匹配前缀树

        优先匹配静态路径段，静态不匹配时回退到通配符
        """
        if index == len(segments):
            # 到达路径末尾，收集此节点上的路由
            matched.extend(node.routes)
            return

        segment = segments[index]

        # 优先静态匹配
        if segment in node.children:
            self._match_trie(node.children[segment], segments, index + 1, matched)

        # 回退到通配符匹配
        if node.wildcard is not None:
            self._match_trie(node.wildcard, segments, index + 1, matched)

    def clear(self):
        """清空前缀树"""
        self.root = RouteTrieNode()
        self.regex_routes.clear()

    @staticmethod
    def _split_path(path: str) -> list[str]:
        """将路径拆分为段，去除空段"""
        return [s for s in path.strip("/").split("/") if s]
