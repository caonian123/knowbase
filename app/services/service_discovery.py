"""服务发现与健康检查服务
管理服务节点注册、健康检查、自动剔除与恢复
"""
import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from abc import ABC, abstractmethod

import aiohttp

from app.core.redis_client import get_redis
from app.core.database import AsyncSessionLocal
from app.models.service_node import ServiceNode
from app.models.service_config import ServiceConfig
from app.services.config_watcher import ConfigWatcher

from sqlalchemy import select, update

logger = logging.getLogger(__name__)


def _parse_jsonb(value, default=None):
    """确保 JSONB 字段为 dict/list 类型（兼容 asyncpg 返回 str 的情况）"""
    if value is None:
        return default if default is not None else {}
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return default if default is not None else {}
    return value


class ServiceDiscoveryABC(ABC):
    """服务发现抽象基类"""

    @abstractmethod
    async def get_healthy_nodes(self, service_name: str) -> List[Dict[str, Any]]:
        """获取指定服务的所有健康可用节点"""
        pass

    @abstractmethod
    async def register_node(self, service_name: str, node: Dict[str, Any]) -> None:
        """注册一个服务节点"""
        pass

    @abstractmethod
    async def invalidate_pool_cache(self, service_name: str) -> None:
        """使节点池缓存失效"""
        pass


class RedisDiscovery(ServiceDiscoveryABC):
    """基于 Redis + 数据库的服务发现实现"""

    @staticmethod
    async def get_healthy_nodes(service_name: str) -> List[Dict[str, Any]]:
        """获取指定服务的所有健康可用节点"""
        # 先查Redis缓存
        redis = await get_redis()
        pool_key = f"routing:pool:{service_name}"
        cached = await redis.get(pool_key)
        if cached:
            try:
                nodes = json.loads(cached)
                # 过滤掉不健康的
                healthy_nodes = [n for n in nodes if n.get("is_healthy", True) and n.get("is_enabled", True)]
                if healthy_nodes:
                    return healthy_nodes
            except (json.JSONDecodeError, TypeError):
                pass

        # 查数据库
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ServiceNode).where(
                    ServiceNode.service_name == service_name,
                    ServiceNode.is_enabled == True,
                    ServiceNode.is_healthy == True,
                )
            )
            nodes = result.scalars().all()

            node_list = []
            for node in nodes:
                node_list.append({
                    "id": node.id,
                    "node_id": node.node_id,
                    "service_name": node.service_name,
                    "address": node.address,
                    "weight": node.weight,
                    "version": _parse_jsonb(node.health_check_config, {}).get("version", ""),
                    "is_healthy": node.is_healthy,
                    "is_enabled": node.is_enabled,
                    "active_connections": 0,
                })

            # 缓存到Redis
            if node_list:
                await redis.setex(pool_key, 60, json.dumps(node_list, default=str))

            return node_list

    @staticmethod
    async def register_node(service_name: str, node: Dict[str, Any]) -> None:
        """注册一个服务节点"""
        async with AsyncSessionLocal() as db:
            new_node = ServiceNode(
                node_id=node.get("node_id"),
                service_name=service_name,
                address=node.get("address"),
                weight=node.get("weight", 100),
                is_enabled=True,
                is_healthy=True,
                health_check_config=node.get("health_check_config", {}),
                exclusion_rules=node.get("exclusion_rules", []),
            )
            db.add(new_node)
            await db.commit()
            await db.refresh(new_node)

        # 使缓存失效
        await RedisDiscovery.invalidate_pool_cache(service_name)
        logger.info(f"Node registered: {node.get('node_id')} for service {service_name}")

    @staticmethod
    async def invalidate_pool_cache(service_name: str) -> None:
        """使节点池缓存失效"""
        redis = await get_redis()
        await redis.delete(f"routing:pool:{service_name}")
        await ConfigWatcher.publish_update("routing", f"pool:{service_name}", "update")


class NacosDiscovery(ServiceDiscoveryABC):
    """基于 Nacos 的服务发现实现（预留）"""

    async def get_healthy_nodes(self, service_name: str) -> List[Dict[str, Any]]:
        """获取指定服务的所有健康可用节点"""
        # TODO: 实现 Nacos 服务发现
        logger.warning("NacosDiscovery not implemented yet, returning empty list")
        return []

    async def register_node(self, service_name: str, node: Dict[str, Any]) -> None:
        """注册一个服务节点"""
        # TODO: 实现 Nacos 服务注册
        logger.warning("NacosDiscovery not implemented yet")

    async def invalidate_pool_cache(self, service_name: str) -> None:
        """使节点池缓存失效"""
        pass


# 全局服务发现实例（默认使用 RedisDiscovery）
_service_discovery_instance: Optional[ServiceDiscoveryABC] = None


def get_service_discovery() -> ServiceDiscoveryABC:
    """获取服务发现实例"""
    global _service_discovery_instance
    if _service_discovery_instance is None:
        _service_discovery_instance = RedisDiscovery()
    return _service_discovery_instance


def set_service_discovery(instance: ServiceDiscoveryABC) -> None:
    """设置服务发现实例（用于切换实现）"""
    global _service_discovery_instance
    _service_discovery_instance = instance
    logger.info(f"ServiceDiscovery implementation changed to: {type(instance).__name__}")


# 兼容旧代码的接口
class ServiceDiscovery:
    """兼容旧代码的服务发现包装类"""

    @staticmethod
    async def get_healthy_nodes(service_name: str) -> List[Dict[str, Any]]:
        """获取指定服务的所有健康可用节点"""
        return await get_service_discovery().get_healthy_nodes(service_name)

    @staticmethod
    async def invalidate_pool_cache(service_name: str) -> None:
        """使节点池缓存失效"""
        return await get_service_discovery().invalidate_pool_cache(service_name)


class HealthChecker:
    """健康检查器"""

    def __init__(self, check_interval: int = 10):
        self.check_interval = check_interval
        self._running = False

    async def start(self):
        """启动健康检查循环"""
        self._running = True
        while self._running:
            try:
                await self.check_all_nodes()
            except Exception as e:
                logger.error(f"Health check error: {e}")
            await asyncio.sleep(self.check_interval)

    def stop(self):
        self._running = False

    async def check_all_nodes(self):
        """检查所有启用的节点"""
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ServiceNode).where(ServiceNode.is_enabled == True)
            )
            nodes = result.scalars().all()

            # 并发检查
            tasks = [self._check_node(node) for node in nodes]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for node, result in zip(nodes, results):
                is_healthy = result if isinstance(result, bool) else False
                if node.is_healthy != is_healthy:
                    # 状态变化，更新数据库和Redis
                    node.is_healthy = is_healthy
                    node.last_health_check = datetime.now(timezone.utc)
                    await db.commit()

                    # 更新Redis节点健康状态
                    redis = await get_redis()
                    health_key = f"routing:node_health:{node.node_id}"
                    await redis.setex(health_key, 60, "1" if is_healthy else "0")

                    # 使节点池缓存失效
                    await ServiceDiscovery.invalidate_pool_cache(node.service_name)

                    # 检查是否需要自动剔除
                    if not is_healthy:
                        await self._check_exclusion_rules(node)

                    logger.info(f"Node {node.node_id} health changed: {is_healthy}")
                else:
                    # 更新检查时间
                    node.last_health_check = datetime.now(timezone.utc)
                    await db.commit()

    async def _check_node(self, node: ServiceNode) -> bool:
        """检查单个节点健康状态"""
        config = _parse_jsonb(node.health_check_config, {})
        check_type = config.get("type", "http")

        try:
            if check_type == "http":
                return await self._check_http(node.address, config)
            elif check_type == "tcp":
                return await self._check_tcp(node.address, config)
        except Exception as e:
            logger.debug(f"Health check failed for {node.node_id}: {e}")
            return False

        return False

    @staticmethod
    async def _check_http(address: str, config: dict) -> bool:
        """HTTP健康检查"""
        endpoint = config.get("endpoint", "/health")
        method = config.get("method", "GET")
        expected_status = config.get("expected_status", [200])
        timeout = config.get("timeout", 5)

        url = f"{address}{endpoint}"
        client_timeout = aiohttp.ClientTimeout(total=timeout)

        async with aiohttp.ClientSession(timeout=client_timeout) as session:
            async with session.request(method=method, url=url) as response:
                return response.status in expected_status

    @staticmethod
    async def _check_tcp(address: str, config: dict) -> bool:
        """TCP健康检查"""
        timeout = config.get("timeout", 3)
        host = address.replace("http://", "").replace("https://", "")
        port = config.get("port", 80)

        if ":" in host:
            parts = host.split(":")
            host = parts[0]
            port = int(parts[1])

        try:
            _, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port),
                timeout=timeout,
            )
            writer.close()
            await writer.wait_closed()
            return True
        except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
            return False

    async def _check_exclusion_rules(self, node: ServiceNode):
        """检查节点剔除规则"""
        rules = _parse_jsonb(node.exclusion_rules, [])
        redis = await get_redis()

        for rule in rules:
            rule_type = rule.get("type", "")

            if rule_type == "consecutive_failures":
                # 检查连续失败次数
                fail_key = f"routing:node_failures:{node.node_id}"
                fail_count = await redis.incr(fail_key)
                await redis.expire(fail_key, 300)

                threshold = rule.get("threshold", 3)
                if fail_count >= threshold:
                    await self._exclude_node(node, rule_type)
                    return

            elif rule_type == "error_rate":
                # 错误率检查 - 基于Redis统计
                window = rule.get("window", 300)
                threshold = rule.get("threshold", 0.5)
                stats_key = f"routing:node_stats:{node.node_id}"
                stats = await redis.hgetall(stats_key)

                if stats:
                    total = int(stats.get("total", 0))
                    errors = int(stats.get("errors", 0))
                    if total > 0 and (errors / total) > threshold:
                        await self._exclude_node(node, rule_type)
                        return

    async def _exclude_node(self, node: ServiceNode, reason: str):
        """剔除不健康节点"""
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(ServiceNode)
                .where(ServiceNode.id == node.id)
                .values(is_enabled=False)
            )
            await db.commit()

        # 清除失败计数
        redis = await get_redis()
        await redis.delete(f"routing:node_failures:{node.node_id}")

        # 使节点池缓存失效
        await ServiceDiscovery.invalidate_pool_cache(node.service_name)

        logger.warning(f"Node {node.node_id} excluded due to: {reason}")

    @staticmethod
    async def check_single_node(node_id: str) -> bool:
        """手动检查单个节点"""
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ServiceNode).where(ServiceNode.node_id == node_id)
            )
            node = result.scalar_one_or_none()
            if not node:
                return False

            checker = HealthChecker()
            return await checker._check_node(node)


# 全局健康检查器实例
health_checker = HealthChecker(check_interval=600)
