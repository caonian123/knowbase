"""OAuth2.0 Token Introspection 认证器"""
import httpx
import logging
from typing import Optional
from dataclasses import dataclass

from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)


@dataclass
class OAuth2Provider:
    """OAuth2.0 提供者配置"""
    name: str
    introspection_url: str
    client_id: str
    client_secret: str
    userinfo_url: Optional[str] = None


class OAuth2Service:
    """OAuth2.0 Token Introspection 服务"""

    # 已注册的 OAuth2 提供者
    _providers: dict[str, OAuth2Provider] = {}

    @classmethod
    def register_provider(cls, provider: OAuth2Provider):
        """注册 OAuth2 提供者"""
        cls._providers[provider.name] = provider

    @classmethod
    def get_provider(cls, name: str) -> Optional[OAuth2Provider]:
        return cls._providers.get(name)

    async def introspect_token(self, token: str, provider_name: str = "default") -> Optional[dict]:
        """
        通过 Token Introspection (RFC 7662) 验证 Token
        返回: {"active": True, "user_id": ..., "scope": ..., ...} 或 None
        """
        provider = self._providers.get(provider_name)
        if not provider:
            logger.warning(f"OAuth2 provider '{provider_name}' not configured")
            return None

        # 先检查缓存
        redis = await get_redis()
        cache_key = f"auth:oauth2:introspect:{hash(token)}"
        cached = await redis.get(cache_key)
        if cached:
            import json
            try:
                return json.loads(cached)
            except (json.JSONDecodeError, ValueError):
                pass

        # 调用 Introspection Endpoint
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    provider.introspection_url,
                    data={"token": token},
                    auth=(provider.client_id, provider.client_secret),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                response.raise_for_status()
                token_info = response.json()

            if not token_info.get("active", False):
                return None

            # 获取用户信息（如果配置了 userinfo endpoint）
            user_info = None
            if provider.userinfo_url and token_info.get("active"):
                try:
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        user_response = await client.get(
                            provider.userinfo_url,
                            headers={"Authorization": f"Bearer {token}"},
                        )
                        user_response.raise_for_status()
                        user_info = user_response.json()
                except Exception as e:
                    logger.warning(f"Failed to fetch userinfo from {provider_name}: {e}")

            result = {
                "active": True,
                "user_id": token_info.get("sub") or token_info.get("user_id"),
                "username": token_info.get("username") or (user_info or {}).get("name"),
                "email": token_info.get("email") or (user_info or {}).get("email"),
                "scope": token_info.get("scope", ""),
                "client_id": token_info.get("client_id"),
                "exp": token_info.get("exp"),
                "auth_type": "oauth2",
                "provider": provider_name,
            }

            # 缓存结果（短时间）
            import json
            await redis.setex(cache_key, 60, json.dumps(result, default=str))

            return result

        except httpx.HTTPError as e:
            logger.error(f"OAuth2 introspection failed for {provider_name}: {e}")
            return None
        except Exception as e:
            logger.error(f"OAuth2 introspection error: {e}")
            return None

    async def get_authorization_url(self, provider_name: str = "default",
                                     redirect_uri: str = "",
                                     scope: str = "openid profile email",
                                     state: str = "") -> Optional[str]:
        """获取授权URL（用于 OAuth2 Authorization Code 流程）"""
        provider = self._providers.get(provider_name)
        if not provider:
            return None

        # 这需要 provider 配置中包含 authorization_url
        auth_url = getattr(provider, "authorization_url", None)
        if not auth_url:
            return None

        params = {
            "client_id": provider.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": scope,
            "state": state,
        }
        query = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{auth_url}?{query}"

    async def exchange_code(self, code: str, redirect_uri: str,
                             provider_name: str = "default") -> Optional[dict]:
        """用授权码换取 Token"""
        provider = self._providers.get(provider_name)
        if not provider:
            return None

        token_url = getattr(provider, "token_url", None)
        if not token_url:
            return None

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    token_url,
                    data={
                        "grant_type": "authorization_code",
                        "code": code,
                        "redirect_uri": redirect_uri,
                        "client_id": provider.client_id,
                        "client_secret": provider.client_secret,
                    },
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"OAuth2 code exchange failed: {e}")
            return None


# 全局 OAuth2 服务实例
oauth2_service = OAuth2Service()
