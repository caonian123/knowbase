"""负载均衡器
支持四种策略: 平滑权重轮询(SWRR) / 最少连接(LC) / IP Hash / 随机
"""
import hashlib
import random
import logging
from abc import ABC, abstractmethod
from typing import Optional

from fastapi import Request

logger = logging.getLogger(__name__)


class LoadBalancer(ABC):
    """负载均衡器抽象基类"""

    @abstractmethod
    def select(self, nodes: list[dict], request: Optional[Request] = None) -> Optional[dict]:
        """从节点列表中选择一个节点"""
        pass


class SmoothWeightedRoundRobinBalancer(LoadBalancer):
    """平滑加权轮询负载均衡器（Nginx SWRR 风格）

    避免 WRR 权重展开列表的内存风险，支持大权重值。
    算法：
    1. 每次选择前，所有节点的 current_weight += effective_weight
    2. 选择 current_weight 最大的节点
    3. 被选中节点的 current_weight -= total_weight
    """

    def __init__(self):
        # service_name -> {node_id: current_weight}
        self._current_weights: dict[str, dict[str, int]] = {}

    def select(self, nodes: list[dict], request: Optional[Request] = None) -> Optional[dict]:
        if not nodes:
            return None

        service = nodes[0].get("service_name", "default")

        # 初始化 current_weight 字典
        if service not in self._current_weights:
            self._current_weights[service] = {}

        cw = self._current_weights[service]

        # 计算总权重
        total_weight = 0
        best_node = None
        best_weight = -1

        for node in nodes:
            node_id = node.get("node_id", id(node))
            weight = node.get("weight", 1)
            total_weight += weight

            # 初始化当前权重
            if node_id not in cw:
                cw[node_id] = 0

            # 步骤1: current_weight += effective_weight
            cw[node_id] += weight

            # 步骤2: 选择 current_weight 最大的节点
            if cw[node_id] > best_weight:
                best_weight = cw[node_id]
                best_node = node
                best_node_id = node_id

        if best_node is None:
            return nodes[0]

        # 步骤3: 被选中节点的 current_weight -= total_weight
        cw[best_node_id] -= total_weight

        return best_node


class LeastConnectionsBalancer(LoadBalancer):
    """最少连接负载均衡器"""

    def select(self, nodes: list[dict], request: Optional[Request] = None) -> Optional[dict]:
        if not nodes:
            return None

        # 选择当前连接数最少的节点
        return min(nodes, key=lambda n: n.get("active_connections", 0))


class IPHashBalancer(LoadBalancer):
    """IP Hash负载均衡器（会话保持）"""

    def select(self, nodes: list[dict], request: Optional[Request] = None) -> Optional[dict]:
        if not nodes:
            return None

        # 获取客户端IP
        client_ip = "unknown"
        if request:
            client_ip = getattr(request.state, "client_ip", None)
            if not client_ip:
                client_ip = request.client.host if request.client else "unknown"

        # 一致性哈希
        hash_value = int(hashlib.md5(client_ip.encode()).hexdigest(), 16)
        idx = hash_value % len(nodes)
        return nodes[idx]


class RandomBalancer(LoadBalancer):
    """随机负载均衡器"""

    def select(self, nodes: list[dict], request: Optional[Request] = None) -> Optional[dict]:
        if not nodes:
            return None
        return random.choice(nodes)


class LoadBalancerFactory:
    """负载均衡器工厂"""

    _balancers = {
        "weighted_round_robin": SmoothWeightedRoundRobinBalancer(),
        "least_connections": LeastConnectionsBalancer(),
        "ip_hash": IPHashBalancer(),
        "random": RandomBalancer(),
    }

    @classmethod
    def get_balancer(cls, strategy: str) -> LoadBalancer:
        balancer = cls._balancers.get(strategy)
        if not balancer:
            return cls._balancers["weighted_round_robin"]
        return balancer


load_balancer_factory = LoadBalancerFactory()
