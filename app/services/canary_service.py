"""灰度发布服务
管理灰度发布的创建、阶段推进、暂停、恢复、完成和回滚
"""
import json
import logging
import time
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.core.redis_client import get_redis
from app.models.canary_release import CanaryRelease
from app.services.config_watcher import ConfigWatcher

logger = logging.getLogger(__name__)


def _parse_jsonb(value, default=None):
    """确保 JSONB 字段为 dict 类型（兼容 asyncpg 返回 str 的情况）"""
    if value is None:
        return default if default is not None else {}
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return default if default is not None else {}
    return value


class CanaryReleaseStatus:
    CREATED = "created"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ROLLED_BACK = "rolled_back"


class CanaryService:
    """灰度发布服务"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_release(self, release_id: str, service_name: str,
                             config: dict, created_by: Optional[int] = None) -> CanaryRelease:
        """创建灰度发布"""
        release = CanaryRelease(
            release_id=release_id,
            service_name=service_name,
            config=config,
            status=CanaryReleaseStatus.CREATED,
            current_stage=0,
            created_by=created_by,
        )
        self.db.add(release)
        await self.db.commit()
        await self.db.refresh(release)
        return release

    async def start_release(self, release_id: str) -> CanaryRelease:
        """开始灰度发布"""
        release = await self._get_release(release_id)
        if not release:
            raise ValueError(f"Release {release_id} not found")
        if release.status != CanaryReleaseStatus.CREATED:
            raise ValueError(f"Release {release_id} cannot be started from status {release.status}")

        release.status = CanaryReleaseStatus.ACTIVE
        release.current_stage = 0
        release.started_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(release)

        # 加载第一阶段路由到Redis
        await self._load_stage_config(release)
        return release

    async def pause_release(self, release_id: str) -> CanaryRelease:
        """暂停灰度发布"""
        release = await self._get_release(release_id)
        if not release:
            raise ValueError(f"Release {release_id} not found")
        if release.status != CanaryReleaseStatus.ACTIVE:
            raise ValueError(f"Release {release_id} cannot be paused from status {release.status}")

        release.status = CanaryReleaseStatus.PAUSED
        await self.db.commit()
        await self.db.refresh(release)
        return release

    async def resume_release(self, release_id: str) -> CanaryRelease:
        """恢复灰度发布"""
        release = await self._get_release(release_id)
        if not release:
            raise ValueError(f"Release {release_id} not found")
        if release.status != CanaryReleaseStatus.PAUSED:
            raise ValueError(f"Release {release_id} cannot be resumed from status {release.status}")

        release.status = CanaryReleaseStatus.ACTIVE
        await self.db.commit()
        await self.db.refresh(release)
        return release

    async def advance_stage(self, release_id: str) -> CanaryRelease:
        """推进到下一阶段"""
        release = await self._get_release(release_id)
        if not release:
            raise ValueError(f"Release {release_id} not found")
        if release.status != CanaryReleaseStatus.ACTIVE:
            raise ValueError(f"Release {release_id} cannot be advanced from status {release.status}")

        config = _parse_jsonb(release.config, {})
        stages = config.get("stages", [])
        next_stage = release.current_stage + 1

        if next_stage >= len(stages):
            # 所有阶段完成
            return await self.complete_release(release_id)

        release.current_stage = next_stage
        await self.db.commit()
        await self.db.refresh(release)

        # 加载新阶段路由到Redis
        await self._load_stage_config(release)
        return release

    async def complete_release(self, release_id: str) -> CanaryRelease:
        """完成灰度发布"""
        release = await self._get_release(release_id)
        if not release:
            raise ValueError(f"Release {release_id} not found")

        release.status = CanaryReleaseStatus.COMPLETED
        release.completed_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(release)

        # 清除Redis灰度配置
        redis = await get_redis()
        await redis.delete(f"routing:canary:{release.service_name}")

        # 发布配置更新通知
        await ConfigWatcher.publish_update("routing", f"canary:{release.service_name}", "update")
        return release

    async def rollback_release(self, release_id: str) -> CanaryRelease:
        """回滚灰度发布"""
        release = await self._get_release(release_id)
        if not release:
            raise ValueError(f"Release {release_id} not found")

        release.status = CanaryReleaseStatus.ROLLED_BACK
        release.completed_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(release)

        # 清除Redis灰度配置，恢复原始路由
        redis = await get_redis()
        await redis.delete(f"routing:canary:{release.service_name}")

        # 发布配置更新通知
        await ConfigWatcher.publish_update("routing", f"canary:{release.service_name}", "update")
        return release

    async def get_active_release(self, service_name: str) -> Optional[dict]:
        """获取服务当前活跃的灰度发布"""
        redis = await get_redis()
        cache_key = f"routing:canary:{service_name}"
        cached = await redis.get(cache_key)
        if cached:
            try:
                return json.loads(cached)
            except (json.JSONDecodeError, TypeError):
                pass

        # 查数据库
        result = await self.db.execute(
            select(CanaryRelease).where(
                CanaryRelease.service_name == service_name,
                CanaryRelease.status == CanaryReleaseStatus.ACTIVE,
            )
        )
        release = result.scalar_one_or_none()
        if not release:
            return None

        config = _parse_jsonb(release.config, {})
        stages = config.get("stages", [])
        current_idx = release.current_stage

        if current_idx >= len(stages):
            return None

        current_stage = stages[current_idx]
        canary_data = {
            "release_id": release.release_id,
            "service_name": service_name,
            "current_stage": current_idx,
            "routes": current_stage.get("routes", []),
        }

        # 缓存到Redis
        await redis.setex(cache_key, 300, json.dumps(canary_data, default=str))
        return canary_data

    async def apply_canary_weights(self, nodes: list[dict], canary_config: dict,
                                   request: Optional[object] = None) -> list[dict]:
        """根据灰度发布配置调整节点权重"""
        canary_routes = canary_config.get("routes", [])
        if not canary_routes:
            return nodes

        # 为每个版本创建虚拟节点权重映射
        version_weights = {}
        for route in canary_routes:
            version = route.get("version", "")
            weight = route.get("weight", 0)
            version_weights[version] = weight

        # 调整节点权重
        adjusted_nodes = []
        for node in nodes:
            node_version = node.get("version", "")
            if node_version in version_weights:
                adjusted_node = {**node, "weight": version_weights[node_version]}
                adjusted_nodes.append(adjusted_node)
            else:
                adjusted_nodes.append(node)

        return adjusted_nodes

    async def _load_stage_config(self, release: CanaryRelease):
        """将当前阶段配置加载到Redis"""
        config = _parse_jsonb(release.config, {})
        stages = config.get("stages", [])
        current_idx = release.current_stage

        if current_idx >= len(stages):
            return

        current_stage = stages[current_idx]
        canary_data = {
            "release_id": release.release_id,
            "service_name": release.service_name,
            "current_stage": current_idx,
            "routes": current_stage.get("routes", []),
        }

        redis = await get_redis()
        cache_key = f"routing:canary:{release.service_name}"
        await redis.setex(cache_key, 300, json.dumps(canary_data, default=str))

        # 发布配置更新
        await ConfigWatcher.publish_update("routing", f"canary:{release.service_name}", "update")
        logger.info(f"Canary release {release.release_id} stage {current_idx} loaded")

    async def _get_release(self, release_id: str) -> Optional[CanaryRelease]:
        result = await self.db.execute(
            select(CanaryRelease).where(CanaryRelease.release_id == release_id)
        )
        return result.scalar_one_or_none()
