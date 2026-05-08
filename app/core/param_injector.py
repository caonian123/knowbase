"""路由参数注入器
根据路由元数据中的 param_inject_config，在请求处理前注入参数
"""
import logging
from typing import Any, Callable, Optional

from fastapi import HTTPException

logger = logging.getLogger(__name__)


class ParamInjector:
    """参数注入器

    支持的注入来源：
    - header:   从请求 Header 中提取
    - query:    从查询参数中提取
    - context:  从请求上下文（request.state）中提取
    - static:   静态值注入
    - computed: 计算值注入（调用注册的工厂函数）
    """

    def __init__(self):
        # 计算值工厂注册表: name → async (request, config) -> value
        self._computed_factories: dict[str, Callable] = {}

    def register_computed_factory(self, name: str, factory_fn: Callable):
        """注册计算值工厂

        Args:
            name: 工厂名称
            factory_fn: 异步函数，签名 async (request, config) -> value
        """
        self._computed_factories[name] = factory_fn
        logger.debug(f"Registered computed factory: {name}")

    async def inject(self, request, param_config: dict) -> dict:
        """根据配置注入参数

        param_config 示例:
        {
            "tenant_id": {"source": "header", "key": "X-Tenant-Id", "required": true},
            "trace_id": {"source": "context", "key": "request_id"},
            "env": {"source": "static", "value": "production"},
            "user_tier": {"source": "computed", "factory": "user_tier_resolver"}
        }

        Returns:
            注入后的参数字典
        """
        if not param_config:
            return {}

        injected = {}

        for param_name, config in param_config.items():
            source = config.get("source", "static")

            try:
                value = await self._resolve_source(request, param_name, source, config)
                injected[param_name] = value

            except HTTPException:
                raise
            except Exception as e:
                if config.get("required"):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Required parameter injection failed: {param_name} ({e})"
                    )
                logger.debug(f"Param injection failed for {param_name}: {e}")
                injected[param_name] = config.get("default")

        return injected

    async def _resolve_source(
        self, request, param_name: str, source: str, config: dict
    ) -> Any:
        """解析单个参数来源"""
        if source == "header":
            value = request.headers.get(config.get("key", ""))
            if config.get("required") and not value:
                raise HTTPException(
                    status_code=400,
                    detail=f"Missing required header: {config.get('key')}"
                )
            return value

        elif source == "query":
            return request.query_params.get(config.get("key", ""))

        elif source == "context":
            return getattr(request.state, config.get("key", ""), None)

        elif source == "static":
            return config.get("value")

        elif source == "computed":
            factory_name = config.get("factory", "")
            factory = self._computed_factories.get(factory_name)
            if factory:
                return await factory(request, config)
            logger.warning(f"Computed factory not found: {factory_name}")
            return None

        else:
            logger.warning(f"Unknown param source: {source}")
            return config.get("default")


# 全局参数注入器实例
param_injector = ParamInjector()
