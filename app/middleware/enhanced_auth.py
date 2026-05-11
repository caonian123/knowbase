import asyncio
import logging
from datetime import datetime

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.redis_client import get_redis
from app.core.security import decode_access_token, is_token_blacklisted
from app.services.ip_filter_service import IPFilterService
from app.services.api_key_service import APIKeyService
from app.services.rbac_service import RBACService
from app.services.oauth2_service import oauth2_service
from app.repositories.user_repository import UserRepository
from app.models.auth_log import AuthLog

logger = logging.getLogger(__name__)


class EnhancedAuthMiddleware(BaseHTTPMiddleware):
    """
    增强版认证鉴权中间件
    支持: JWT / API Key / OAuth2.0 Bearer
    功能: IP黑白名单过滤 + 多协议认证 + RBAC权限注入 + 认证日志记录 + JWT黑名单检查
    """

    # 公开路径（无需认证）
    PUBLIC_PATHS = {
        "/health", "/docs", "/redoc", "/openapi.json",
        f"{settings.API_PREFIX}/openapi.json",
        f"{settings.API_PREFIX}/auth/login",
        f"{settings.API_PREFIX}/auth/refresh",
        f"{settings.API_PREFIX}/captcha",
        "/admin", "/static",
    }

    async def dispatch(self, request: Request, call_next):
        # 中间件开关：关闭时直接放行
        if not settings.AUTH_ENABLED:
            return await call_next(request)

        path = request.url.path

        # 跳过公开路径
        if any(path.startswith(p) for p in self.PUBLIC_PATHS):
            return await call_next(request)

        # 获取客户端IP
        client_ip = self._get_client_ip(request)
        request.state.client_ip = client_ip

        # 使用单个 DB 会话完成所有数据库操作
        async with AsyncSessionLocal() as db:
            # IP过滤（复用同一会话）
            ip_filter = IPFilterService(db=db)
            allowed, reason = await ip_filter.is_allowed(client_ip, whitelist_enabled=settings.IP_WHITELIST_ENABLED)
            if not allowed:
                # 认证日志后台写入
                asyncio.create_task(self._log_auth_async(request, None, "ip_filter", "failure", reason))
                return JSONResponse(
                    status_code=403,
                    content={"code": 403, "message": f"Access denied: {reason}", "data": None},
                )

            # 提取并验证凭证
            credential = self._extract_credential(request)
            if credential:
                identity = await self._authenticate(credential, db)
                if identity:
                    request.state.user_id = identity.get("user_id")
                    request.state.username = identity.get("username")
                    request.state.roles = identity.get("roles", [])
                    request.state.permissions = identity.get("permissions", [])
                    request.state.org_id = identity.get("org_id")
                    request.state.auth_type = identity.get("auth_type")
                    # 认证成功日志后台写入
                    asyncio.create_task(self._log_auth_async(request, identity.get("user_id"), identity.get("auth_type"), "success"))
                else:
                    # 认证失败日志后台写入
                    asyncio.create_task(self._log_auth_async(request, None, credential.get("type", "unknown"), "failure", "Invalid credentials"))
                    return JSONResponse(
                        status_code=401,
                        content={"code": 401, "message": "Invalid credentials", "data": None},
                    )
            else:
                # 无凭证的请求 - 非公开路径返回 401
                asyncio.create_task(self._log_auth_async(request, None, "none", "failure", "No credentials provided"))
                return JSONResponse(
                    status_code=401,
                    content={"code": 401, "message": "Authentication required", "data": None},
                )

        response = await call_next(request)
        return response

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _extract_credential(self, request: Request) -> dict | None:
        # API Key
        api_key = request.headers.get("X-API-Key")
        if api_key:
            return {"type": "api_key", "value": api_key}

        # Bearer Token (JWT / OAuth2)
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
            # JWT 通常包含两个点号
            if token.count(".") == 2:
                return {"type": "jwt", "value": token}
            return {"type": "oauth2", "value": token}

        return None

    async def _authenticate(self, credential: dict, db: AsyncSession) -> dict | None:
        auth_type = credential["type"]
        value = credential["value"]

        if auth_type == "api_key":
            svc = APIKeyService(db)
            data = await svc.verify(value)
            if data:
                return {
                    "user_id": data["user_id"],
                    "permissions": data.get("permissions", []),
                    "auth_type": "api_key",
                }

        elif auth_type == "jwt":
            try:
                # 先检查黑名单
                if await is_token_blacklisted(value):
                    logger.warning("JWT token is blacklisted")
                    return None

                payload = decode_access_token(value)
                if payload:
                    user_id = payload.get("sub")
                    if user_id:
                        # 查询用户补充信息（复用同一 DB 会话）
                        user_repo = UserRepository(db)
                        user = await user_repo.get_by_id(user_id)
                        if user and user.is_active and not user.is_deleted:
                            # 查询RBAC权限（复用同一 DB 会话，失败不阻断认证）
                            perms = set()
                            try:
                                rbac = RBACService(db)
                                perms = await rbac.get_user_permissions(user_id)
                            except Exception as e:
                                logger.warning(f"RBAC query failed for user {user_id}: {e}")

                            return {
                                "user_id": user_id,
                                "username": user.username,
                                "roles": user.permissions or [],
                                "permissions": list(perms),
                                "auth_type": "jwt",
                                "org_id": getattr(user, "org_id", None),
                            }
                        else:
                            logger.warning(f"User not found or inactive: {user_id}")
                    else:
                        logger.warning("JWT payload missing 'sub' claim")
                else:
                    logger.warning("JWT decode failed")
            except Exception as e:
                logger.error(f"JWT authentication error: {e}")
                return None

        elif auth_type == "oauth2":
            # OAuth2.0 Token Introspection
            token_info = await oauth2_service.introspect_token(value)
            if token_info and token_info.get("active"):
                return {
                    "user_id": token_info.get("user_id"),
                    "username": token_info.get("username"),
                    "permissions": token_info.get("scope", "").split() if token_info.get("scope") else [],
                    "auth_type": "oauth2",
                }

        return None

    async def _log_auth(self, request: Request, user_id: str | None,
                        auth_type: str, status: str, failure_reason: str | None = None):
        """记录认证日志（同步版本，保留向后兼容）"""
        try:
            async with AsyncSessionLocal() as db:
                log = AuthLog(
                    user_id=user_id,
                    auth_type=auth_type,
                    ip_address=getattr(request.state, "client_ip", None) or self._get_client_ip(request),
                    user_agent=request.headers.get("user-agent", ""),
                    request_path=request.url.path,
                    status=status,
                    failure_reason=failure_reason,
                )
                db.add(log)
                await db.commit()
        except Exception:
            pass  # 日志记录失败不应阻塞请求

        # Phase 6: Prometheus 认证指标
        try:
            from app.core.metrics import auth_attempts_total
            auth_attempts_total.labels(auth_type=auth_type, status=status).inc()
        except Exception:
            pass

    @staticmethod
    async def _log_auth_async(request: Request, user_id: str | None,
                              auth_type: str, status: str, failure_reason: str | None = None):
        """后台任务：异步记录认证日志，不阻塞响应"""
        try:
            async with AsyncSessionLocal() as db:
                log = AuthLog(
                    user_id=user_id,
                    auth_type=auth_type,
                    ip_address=getattr(request.state, "client_ip", None) or "unknown",
                    user_agent=request.headers.get("user-agent", ""),
                    request_path=request.url.path,
                    status=status,
                    failure_reason=failure_reason,
                )
                db.add(log)
                await db.commit()
        except Exception:
            pass

        # Phase 6: Prometheus 认证指标
        try:
            from app.core.metrics import auth_attempts_total
            auth_attempts_total.labels(auth_type=auth_type, status=status).inc()
        except Exception:
            pass
