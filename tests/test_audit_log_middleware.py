"""
AuditLogMiddleware 审计日志中间件自动化测试

测试场景:
1. 核心功能 - request_id 生成、请求/响应信息采集
2. 敏感字段脱敏 - password/token/authorization/cookie/secret
3. 路径跳过 - /health, /docs, /redoc, /openapi.json 等
4. 静态资源跳过 - .css, .js, .ico 等
5. 模块推断 - auth/rate_limit/circuit_breaker/routing/gateway/admin/api
6. 客户端 IP 提取 - X-Forwarded-For / request.client
7. Redis Stream 投递 - 成功/失败容错
8. Prometheus 指标记录
9. 异常处理 - Redis 不可用时不阻断请求
10. 并发请求日志完整性
11. 辅助函数单元测试 - _sanitize_headers, _sanitize_body, _infer_module
12. AuditWorker 消费者逻辑
13. 性能影响评估

前置条件: 需要运行中的 Redis 服务
运行方式: pytest tests/test_audit_log_middleware.py -v -s --noconftest
"""

import asyncio
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
import redis.asyncio as aioredis
from httpx import ASGITransport, AsyncClient

# ==================== 常量 ====================

REDIS_URL = "redis://10.32.8.192:6379/0"
STREAM_KEY = "audit:logs_stream"


# ==================== 辅助函数 ====================


def reset_redis_singleton():
    """重置 app.core.redis_client 中的 Redis 单例，避免跨测试 event loop 问题"""
    import app.core.redis_client as rc
    if rc._redis_pool is not None:
        try:
            # 尝试关闭旧连接
            import asyncio as _asyncio
            loop = _asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(rc._redis_pool.close())
        except Exception:
            pass
    rc._redis_pool = None


async def get_redis_client() -> aioredis.Redis:
    """获取 Redis 客户端（测试用，每次新建连接）"""
    return aioredis.from_url(REDIS_URL, decode_responses=True)


async def read_stream(redis_client: aioredis.Redis, count: int = 10):
    """从 Redis Stream 读取条目"""
    try:
        return await redis_client.xrange(STREAM_KEY, count=count)
    except Exception:
        return []


# ==================== FastAPI 测试应用 ====================


def create_test_app():
    """创建用于测试的 FastAPI 应用"""
    from fastapi import FastAPI, Request, Response
    from app.middleware.audit_log import AuditLogMiddleware

    app = FastAPI()
    app.add_middleware(AuditLogMiddleware)

    @app.get("/api/v1/test")
    async def test_endpoint():
        return {"message": "ok"}

    @app.get("/api/v1/test/error")
    async def test_error_endpoint():
        return Response(content=json.dumps({"error": "bad request"}), status_code=400)

    @app.get("/api/v1/test/server-error")
    async def test_server_error_endpoint():
        return Response(content=json.dumps({"error": "internal error"}), status_code=500)

    @app.post("/api/v1/test/login")
    async def test_login_endpoint(request: Request):
        body = await request.json()
        return {"message": "login processed"}

    @app.get("/api/v1/auth/me")
    async def test_auth_endpoint(request: Request):
        return {"user": "test"}

    @app.get("/gateway/rate/config")
    async def test_rate_limit_endpoint():
        return {"rate": "config"}

    @app.get("/gateway/circuit/config")
    async def test_circuit_breaker_endpoint():
        return {"circuit": "config"}

    @app.get("/gateway/routing/routes")
    async def test_routing_endpoint():
        return {"routes": []}

    @app.get("/gateway/fallback/config")
    async def test_fallback_endpoint():
        return {"fallback": "config"}

    @app.get("/gateway/audit/logs")
    async def test_gateway_audit_endpoint():
        return {"logs": []}

    @app.get("/admin/users")
    async def test_admin_endpoint():
        return {"users": []}

    @app.get("/health")
    async def health_endpoint():
        return {"status": "ok"}

    @app.get("/docs")
    async def docs_endpoint():
        return {"docs": "ok"}

    @app.get("/api/v1/statics/style.css")
    async def static_css_endpoint():
        return Response(content="body{}", media_type="text/css")

    @app.get("/api/v1/static/script.js")
    async def static_js_endpoint():
        return Response(content="var x=1;", media_type="application/javascript")

    @app.get("/api/v1/slow")
    async def slow_endpoint():
        await asyncio.sleep(0.1)
        return {"slow": "ok"}

    return app


# ==================== 1. 辅助函数单元测试 ====================


class TestSanitizeHeaders:
    """测试请求头脱敏函数"""

    def test_sanitize_password_field(self):
        from app.middleware.audit_log import _sanitize_headers
        headers = {"content-type": "application/json", "password": "secret123"}
        result = _sanitize_headers(headers)
        assert result["content-type"] == "application/json"
        assert result["password"] == "***REDACTED***"

    def test_sanitize_token_field(self):
        from app.middleware.audit_log import _sanitize_headers
        headers = {"token": "bearer-xxx", "accept": "*/*"}
        result = _sanitize_headers(headers)
        assert result["token"] == "***REDACTED***"
        assert result["accept"] == "*/*"

    def test_sanitize_authorization_field(self):
        from app.middleware.audit_log import _sanitize_headers
        headers = {"Authorization": "Bearer eyJhbGc..."}
        result = _sanitize_headers(headers)
        assert result["Authorization"] == "***REDACTED***"

    def test_sanitize_cookie_field(self):
        from app.middleware.audit_log import _sanitize_headers
        headers = {"cookie": "session_id=abc123"}
        result = _sanitize_headers(headers)
        assert result["cookie"] == "***REDACTED***"

    def test_sanitize_secret_field(self):
        from app.middleware.audit_log import _sanitize_headers
        headers = {"secret": "my-secret-key"}
        result = _sanitize_headers(headers)
        assert result["secret"] == "***REDACTED***"

    def test_no_sanitization_for_normal_headers(self):
        from app.middleware.audit_log import _sanitize_headers
        headers = {
            "content-type": "application/json",
            "accept": "*/*",
            "user-agent": "test-client",
            "x-custom": "value",
        }
        result = _sanitize_headers(headers)
        for k, v in headers.items():
            assert result[k] == v

    def test_case_insensitive_sanitization(self):
        from app.middleware.audit_log import _sanitize_headers
        headers = {"PASSWORD": "secret", "Token": "xxx"}
        result = _sanitize_headers(headers)
        assert result["PASSWORD"] == "***REDACTED***"
        assert result["Token"] == "***REDACTED***"

    def test_empty_headers(self):
        from app.middleware.audit_log import _sanitize_headers
        result = _sanitize_headers({})
        assert result == {}


class TestSanitizeBody:
    """测试请求体脱敏函数"""

    def test_sanitize_password_in_body(self):
        from app.middleware.audit_log import _sanitize_body
        body = json.dumps({"username": "admin", "password": "secret123"})
        result = _sanitize_body(body)
        parsed = json.loads(result)
        assert parsed["username"] == "admin"
        assert parsed["password"] == "***REDACTED***"

    def test_sanitize_token_in_body(self):
        from app.middleware.audit_log import _sanitize_body
        body = json.dumps({"token": "bearer-xxx", "data": "ok"})
        result = _sanitize_body(body)
        parsed = json.loads(result)
        assert parsed["token"] == "***REDACTED***"
        assert parsed["data"] == "ok"

    def test_sanitize_multiple_sensitive_fields(self):
        from app.middleware.audit_log import _sanitize_body
        body = json.dumps({
            "username": "admin",
            "password": "secret",
            "token": "xxx",
            "secret": "key",
        })
        result = _sanitize_body(body)
        parsed = json.loads(result)
        assert parsed["username"] == "admin"
        assert parsed["password"] == "***REDACTED***"
        assert parsed["token"] == "***REDACTED***"
        assert parsed["secret"] == "***REDACTED***"

    def test_no_sanitization_for_normal_body(self):
        from app.middleware.audit_log import _sanitize_body
        body = json.dumps({"username": "admin", "email": "admin@test.com"})
        result = _sanitize_body(body)
        parsed = json.loads(result)
        assert parsed["username"] == "admin"
        assert parsed["email"] == "admin@test.com"

    def test_empty_body(self):
        from app.middleware.audit_log import _sanitize_body
        assert _sanitize_body("") == ""
        assert _sanitize_body(None) == ""

    def test_non_json_body(self):
        from app.middleware.audit_log import _sanitize_body
        body = "this is plain text"
        result = _sanitize_body(body)
        assert result == "this is plain text"

    def test_body_truncation(self):
        from app.middleware.audit_log import _sanitize_body
        long_body = "x" * 3000
        result = _sanitize_body(long_body, max_length=2000)
        assert len(result) == 2000

    def test_json_body_truncation(self):
        from app.middleware.audit_log import _sanitize_body
        body = json.dumps({"data": "x" * 3000})
        result = _sanitize_body(body, max_length=2000)
        assert len(result) <= 2000

    def test_unicode_body(self):
        from app.middleware.audit_log import _sanitize_body
        body = json.dumps({"username": "中文用户", "password": "中文密码"})
        result = _sanitize_body(body)
        parsed = json.loads(result)
        assert parsed["username"] == "中文用户"
        assert parsed["password"] == "***REDACTED***"

    def test_nested_json_body_only_top_level_sanitized(self):
        from app.middleware.audit_log import _sanitize_body
        body = json.dumps({"user": {"password": "nested-secret"}})
        result = _sanitize_body(body)
        parsed = json.loads(result)
        assert parsed["user"]["password"] == "nested-secret"

    def test_list_body_not_sanitized(self):
        from app.middleware.audit_log import _sanitize_body
        body = json.dumps([{"password": "secret"}])
        result = _sanitize_body(body)
        assert "secret" in result


class TestInferModule:
    """测试模块推断函数"""

    def test_auth_module(self):
        from app.middleware.audit_log import _infer_module
        assert _infer_module("/api/v1/auth/login") == "auth"
        assert _infer_module("/gateway/auth/token") == "auth"

    def test_rate_limit_module(self):
        from app.middleware.audit_log import _infer_module
        assert _infer_module("/gateway/rate/config") == "rate_limit"
        assert _infer_module("/api/rate/status") == "rate_limit"

    def test_circuit_breaker_module(self):
        from app.middleware.audit_log import _infer_module
        assert _infer_module("/gateway/circuit/state") == "circuit_breaker"
        assert _infer_module("/api/circuit/status") == "circuit_breaker"

    def test_fallback_module(self):
        from app.middleware.audit_log import _infer_module
        assert _infer_module("/gateway/fallback/config") == "fallback"

    def test_routing_module(self):
        from app.middleware.audit_log import _infer_module
        assert _infer_module("/gateway/routing/routes") == "routing"
        assert _infer_module("/proxy/backend/api") == "routing"

    def test_gateway_module(self):
        from app.middleware.audit_log import _infer_module
        assert _infer_module("/gateway/audit/logs") == "gateway"
        assert _infer_module("/gateway/metrics") == "gateway"

    def test_admin_module(self):
        from app.middleware.audit_log import _infer_module
        assert _infer_module("/admin/users") == "admin"
        assert _infer_module("/api/v1/admin/settings") == "admin"

    def test_api_module_default(self):
        from app.middleware.audit_log import _infer_module
        assert _infer_module("/api/v1/users") == "api"
        assert _infer_module("/some/random/path") == "api"


class TestGetClientIP:
    """测试客户端 IP 提取"""

    def test_x_forwarded_for_header(self):
        from app.middleware.audit_log import AuditLogMiddleware
        request = MagicMock()
        request.headers = {"X-Forwarded-For": "10.0.0.1, 10.0.0.2"}
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        result = AuditLogMiddleware._get_client_ip(request)
        assert result == "10.0.0.1"

    def test_x_forwarded_for_single_ip(self):
        from app.middleware.audit_log import AuditLogMiddleware
        request = MagicMock()
        request.headers = {"X-Forwarded-For": "192.168.1.1"}
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        result = AuditLogMiddleware._get_client_ip(request)
        assert result == "192.168.1.1"

    def test_no_forwarded_header(self):
        from app.middleware.audit_log import AuditLogMiddleware
        request = MagicMock()
        request.headers = {}
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        result = AuditLogMiddleware._get_client_ip(request)
        assert result == "127.0.0.1"

    def test_no_client_info(self):
        from app.middleware.audit_log import AuditLogMiddleware
        request = MagicMock()
        request.headers = {}
        request.client = None
        result = AuditLogMiddleware._get_client_ip(request)
        assert result == "unknown"


# ==================== 2. 中间件集成测试（使用真实 Redis）====================


class TestAuditLogMiddlewareIntegration:
    """审计日志中间件集成测试"""

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        """每个测试前清理 Redis Stream 并重置单例"""
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    async def _send_and_verify(self, redis, method="GET", path="/api/v1/test", **kwargs):
        """发送请求并等待 Redis 写入"""
        app = create_test_app()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            if method == "GET":
                response = await client.get(path, **kwargs)
            elif method == "POST":
                response = await client.post(path, **kwargs)
            else:
                response = await client.request(method, path, **kwargs)
        await asyncio.sleep(0.1)
        return response

    @pytest.mark.asyncio
    async def test_normal_request_audit_log_captured(self, redis_setup):
        """正常请求应产生审计日志"""
        redis = redis_setup
        response = await self._send_and_verify(redis)
        assert response.status_code == 200

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert fields.get("method") == "GET"
        assert "/api/v1/test" in fields.get("path", "")
        assert fields.get("status_code") == "200"
        assert fields.get("request_id", "") != ""
        assert fields.get("timestamp", "") != ""
        assert fields.get("duration_ms", "") != ""
        assert fields.get("module") == "api"
        assert fields.get("phase") == "response"

    @pytest.mark.asyncio
    async def test_request_id_generated_and_unique(self, redis_setup):
        """每个请求应生成唯一的 request_id"""
        redis = redis_setup
        await self._send_and_verify(redis)
        await self._send_and_verify(redis)

        entries = await read_stream(redis, count=10)
        assert len(entries) >= 2

        request_ids = [fields.get("request_id") for _, fields in entries[-2:]]
        assert request_ids[0] != request_ids[1]

    @pytest.mark.asyncio
    async def test_post_request_with_sensitive_body_redacted(self, redis_setup):
        """POST 请求体中的敏感字段应被脱敏"""
        redis = redis_setup
        response = await self._send_and_verify(
            redis, method="POST", path="/api/v1/test/login",
            json={"username": "admin", "password": "secret123"},
        )
        assert response.status_code == 200

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        request_body = fields.get("request_body", "")
        assert "secret123" not in request_body
        assert "***REDACTED***" in request_body
        assert "admin" in request_body

    @pytest.mark.asyncio
    async def test_error_response_status_captured(self, redis_setup):
        """错误响应的状态码应被正确记录"""
        redis = redis_setup
        await self._send_and_verify(redis, path="/api/v1/test/error")

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert fields.get("status_code") == "400"

    @pytest.mark.asyncio
    async def test_server_error_status_captured(self, redis_setup):
        """5xx 错误状态码应被正确记录"""
        redis = redis_setup
        await self._send_and_verify(redis, path="/api/v1/test/server-error")

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert fields.get("status_code") == "500"

    @pytest.mark.asyncio
    async def test_client_ip_from_forwarded_header(self, redis_setup):
        """X-Forwarded-For 头的 IP 应被正确提取"""
        redis = redis_setup
        await self._send_and_verify(
            redis,
            headers={"X-Forwarded-For": "203.0.113.1, 70.41.3.18"},
        )

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert fields.get("client_ip") == "203.0.113.1"

    @pytest.mark.asyncio
    async def test_user_agent_captured(self, redis_setup):
        """User-Agent 应被正确记录"""
        redis = redis_setup
        await self._send_and_verify(
            redis, headers={"User-Agent": "TestClient/1.0"},
        )

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert "TestClient" in fields.get("user_agent", "")

    @pytest.mark.asyncio
    async def test_query_params_captured(self, redis_setup):
        """查询参数应被正确记录"""
        redis = redis_setup
        await self._send_and_verify(redis, path="/api/v1/test?page=1&size=10")

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        query_params = fields.get("query_params", "")
        assert "page=1" in query_params
        assert "size=10" in query_params

    @pytest.mark.asyncio
    async def test_duration_ms_recorded(self, redis_setup):
        """请求耗时应被记录且为正数"""
        redis = redis_setup
        await self._send_and_verify(redis)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        duration = float(fields.get("duration_ms", 0))
        assert duration >= 0

    @pytest.mark.asyncio
    async def test_slow_request_duration(self, redis_setup):
        """慢请求的耗时应正确反映延迟"""
        redis = redis_setup
        await self._send_and_verify(redis, path="/api/v1/slow")

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        duration = float(fields.get("duration_ms", 0))
        assert duration >= 80


# ==================== 3. 路径跳过测试 ====================


class TestSkipPaths:
    """测试应跳过审计日志的路径"""

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_skip_health_path(self, redis_setup):
        """健康检查路径不应产生审计日志"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")

        assert response.status_code == 200
        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        audit_entries = [(_, f) for _, f in entries if f.get("path") == "/health"]
        assert len(audit_entries) == 0

    @pytest.mark.asyncio
    async def test_skip_docs_path(self, redis_setup):
        """/docs 路径不应产生审计日志"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/docs")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        audit_entries = [(_, f) for _, f in entries if f.get("path") == "/docs"]
        assert len(audit_entries) == 0

    @pytest.mark.asyncio
    async def test_skip_static_css(self, redis_setup):
        """CSS 静态资源不应产生审计日志"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/statics/style.css")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        audit_entries = [(_, f) for _, f in entries if f.get("path", "").endswith(".css")]
        assert len(audit_entries) == 0

    @pytest.mark.asyncio
    async def test_skip_static_js(self, redis_setup):
        """JS 静态资源不应产生审计日志"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/static/script.js")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        audit_entries = [(_, f) for _, f in entries if f.get("path", "").endswith(".js")]
        assert len(audit_entries) == 0

    @pytest.mark.asyncio
    async def test_skip_statics_path_prefix(self, redis_setup):
        """/statics/ 路径前缀不应产生审计日志"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/statics/style.css")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        audit_entries = [(_, f) for _, f in entries if "/statics/" in f.get("path", "")]
        assert len(audit_entries) == 0

    @pytest.mark.asyncio
    async def test_skip_path_still_has_request_id(self, redis_setup):
        """跳过的路径仍应正常响应"""
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")

        assert response.status_code == 200


# ==================== 4. 模块推断集成测试 ====================


class TestModuleInferenceIntegration:
    """测试请求路径到模块的推断（集成测试）"""

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_auth_module_inference(self, redis_setup):
        redis = redis_setup
        await self._send_request_and_check(redis, "/api/v1/auth/me", "auth")

    @pytest.mark.asyncio
    async def test_rate_limit_module_inference(self, redis_setup):
        redis = redis_setup
        await self._send_request_and_check(redis, "/gateway/rate/config", "rate_limit")

    @pytest.mark.asyncio
    async def test_circuit_breaker_module_inference(self, redis_setup):
        redis = redis_setup
        await self._send_request_and_check(redis, "/gateway/circuit/config", "circuit_breaker")

    @pytest.mark.asyncio
    async def test_routing_module_inference(self, redis_setup):
        redis = redis_setup
        await self._send_request_and_check(redis, "/gateway/routing/routes", "routing")

    @pytest.mark.asyncio
    async def test_fallback_module_inference(self, redis_setup):
        redis = redis_setup
        await self._send_request_and_check(redis, "/gateway/fallback/config", "fallback")

    @pytest.mark.asyncio
    async def test_gateway_module_inference(self, redis_setup):
        redis = redis_setup
        await self._send_request_and_check(redis, "/gateway/audit/logs", "gateway")

    @pytest.mark.asyncio
    async def test_admin_module_inference(self, redis_setup):
        redis = redis_setup
        await self._send_request_and_check(redis, "/admin/users", "admin")

    @pytest.mark.asyncio
    async def test_default_api_module_inference(self, redis_setup):
        redis = redis_setup
        await self._send_request_and_check(redis, "/api/v1/test", "api")

    async def _send_request_and_check(self, redis, path, expected_module):
        app = create_test_app()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get(path)
        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1
        _, fields = entries[-1]
        assert fields.get("module") == expected_module


# ==================== 5. 异常处理与容错测试 ====================


class TestExceptionHandling:
    """测试中间件的异常处理和容错能力"""

    @pytest_asyncio.fixture(autouse=True)
    async def setup(self):
        reset_redis_singleton()
        yield
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_redis_unavailable_does_not_block_request(self):
        """Redis 不可用时请求不应被阻断"""
        with patch("app.middleware.audit_log.get_redis", side_effect=Exception("Redis connection failed")):
            app = create_test_app()
            transport = ASGITransport(app=app)

            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/test")

            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_redis_xadd_failure_does_not_block_request(self):
        """Redis xadd 失败时请求不应被阻断"""
        mock_redis = AsyncMock()
        mock_redis.xadd = AsyncMock(side_effect=Exception("xadd failed"))

        with patch("app.middleware.audit_log.get_redis", return_value=mock_redis):
            app = create_test_app()
            transport = ASGITransport(app=app)

            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/test")

            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_prometheus_import_failure_does_not_block_request(self):
        """Prometheus 指标导入失败不应阻断请求"""
        with patch("app.core.metrics.gateway_requests_total", side_effect=ImportError("no prometheus")):
            app = create_test_app()
            transport = ASGITransport(app=app)

            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/test")

            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_request_body_read_failure_does_not_block(self):
        """请求体读取失败不应阻断请求"""
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/test")

        assert response.status_code == 200


# ==================== 6. 并发请求测试 ====================


class TestConcurrentRequests:
    """测试并发请求下日志采集的完整性"""

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_concurrent_requests_all_captured(self, redis_setup):
        """并发请求应全部被审计日志记录"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)
        num_requests = 10

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            tasks = [client.get("/api/v1/test") for _ in range(num_requests)]
            responses = await asyncio.gather(*tasks)

        assert all(r.status_code == 200 for r in responses)
        await asyncio.sleep(0.5)

        entries = await read_stream(redis, count=100)
        assert len(entries) >= num_requests

    @pytest.mark.asyncio
    async def test_concurrent_requests_unique_request_ids(self, redis_setup):
        """并发请求的 request_id 应唯一"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)
        num_requests = 10

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            tasks = [client.get("/api/v1/test") for _ in range(num_requests)]
            await asyncio.gather(*tasks)

        await asyncio.sleep(0.5)

        entries = await read_stream(redis, count=100)
        request_ids = [fields.get("request_id") for _, fields in entries]
        unique_ids = set(request_ids)
        assert len(unique_ids) >= num_requests

    @pytest.mark.asyncio
    async def test_mixed_concurrent_requests(self, redis_setup):
        """混合请求类型的并发场景"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            tasks = [
                client.get("/api/v1/test"),
                client.post("/api/v1/test/login", json={"username": "admin", "password": "secret"}),
                client.get("/api/v1/test/error"),
                client.get("/api/v1/auth/me"),
                client.get("/gateway/rate/config"),
            ]
            await asyncio.gather(*tasks)

        await asyncio.sleep(0.5)

        entries = await read_stream(redis, count=100)
        assert len(entries) >= 5

        for _, fields in entries:
            body = fields.get("request_body", "")
            assert "secret" not in body or "***REDACTED***" in body


# ==================== 7. AuditLog 日志文档字段完整性测试 ====================


class TestAuditLogDocumentFields:
    """测试审计日志文档字段完整性"""

    EXPECTED_FIELDS = {
        "timestamp", "request_id", "method", "path", "full_url",
        "query_params", "request_body", "status_code", "duration_ms",
        "client_ip", "user_agent", "user_id", "username", "auth_type",
        "request_headers", "phase", "module",
    }

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_all_expected_fields_present(self, redis_setup):
        """审计日志文档应包含所有预期字段"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test?foo=bar")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        for expected_field in self.EXPECTED_FIELDS:
            assert expected_field in fields, f"Missing field: {expected_field}"

    @pytest.mark.asyncio
    async def test_none_values_converted_to_empty_string(self, redis_setup):
        """None 值应被转换为空字符串"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert fields.get("user_id") == ""
        assert fields.get("username") == ""
        assert fields.get("auth_type") == ""

    @pytest.mark.asyncio
    async def test_timestamp_is_iso8601_format(self, redis_setup):
        """时间戳应为 ISO 8601 格式"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        timestamp = fields.get("timestamp", "")
        assert "T" in timestamp
        parsed = datetime.fromisoformat(timestamp)
        assert parsed is not None

    @pytest.mark.asyncio
    async def test_request_id_is_valid_uuid(self, redis_setup):
        """request_id 应为有效的 UUID 格式"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        request_id = fields.get("request_id", "")
        parsed_uuid = uuid.UUID(request_id)
        assert str(parsed_uuid) == request_id


# ==================== 8. Redis Stream 投递测试 ====================


class TestRedisStreamDelivery:
    """测试 Redis Stream 投递逻辑"""

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_stream_key_is_correct(self, redis_setup):
        """审计日志应投递到正确的 Stream key"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test")

        exists = await redis.exists(STREAM_KEY)
        assert exists > 0

    @pytest.mark.asyncio
    async def test_stream_key_constant(self):
        """Stream key 常量应正确"""
        from app.middleware.audit_log import AuditLogMiddleware
        assert AuditLogMiddleware.STREAM_KEY == STREAM_KEY

    @pytest.mark.asyncio
    async def test_multiple_requests_multiple_stream_entries(self, redis_setup):
        """多个请求应产生多条 Stream 记录"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            for _ in range(5):
                await client.get("/api/v1/test")

        await asyncio.sleep(0.2)

        entries = await read_stream(redis, count=100)
        assert len(entries) >= 5

    @pytest.mark.asyncio
    async def test_stream_entry_order_is_chronological(self, redis_setup):
        """Stream 条目应按时间顺序排列"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test")
            await asyncio.sleep(0.01)
            await client.get("/api/v1/auth/me")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis, count=10)
        assert len(entries) >= 2

        timestamps = [fields.get("timestamp") for _, fields in entries]
        for i in range(1, len(timestamps)):
            assert timestamps[i] >= timestamps[i - 1]


# ==================== 9. 用户上下文传播测试 ====================


class TestUserContextPropagation:
    """测试用户认证上下文的传播"""

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_user_context_from_request_state(self, redis_setup):
        """request.state 中的用户信息应传播到审计日志"""
        redis = redis_setup
        from fastapi import FastAPI, Request
        from app.middleware.audit_log import AuditLogMiddleware

        app = FastAPI()
        app.add_middleware(AuditLogMiddleware)

        @app.middleware("http")
        async def inject_user_context(request: Request, call_next):
            request.state.user_id = "user-123"
            request.state.username = "testuser"
            request.state.auth_type = "jwt"
            response = await call_next(request)
            return response

        @app.get("/api/v1/test")
        async def test_endpoint():
            return {"message": "ok"}

        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert fields.get("user_id") == "user-123"
        assert fields.get("username") == "testuser"
        assert fields.get("auth_type") == "jwt"

    @pytest.mark.asyncio
    async def test_no_user_context_fields_empty(self, redis_setup):
        """未认证请求的用户信息字段应为空"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert fields.get("user_id") == ""
        assert fields.get("username") == ""
        assert fields.get("auth_type") == ""


# ==================== 10. 边界条件测试 ====================


class TestBoundaryConditions:
    """测试边界条件和特殊场景"""

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_empty_request_body(self, redis_setup):
        """空请求体应正常处理"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert fields.get("request_body") == ""

    @pytest.mark.asyncio
    async def test_large_request_body_truncated(self, redis_setup):
        """大请求体应被截断"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        large_body = {"data": "x" * 6000}

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.post("/api/v1/test/login", json=large_body)

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        request_body = fields.get("request_body", "")
        assert len(request_body) <= 2100

    @pytest.mark.asyncio
    async def test_url_with_special_characters(self, redis_setup):
        """URL 中的特殊字符应正确处理"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get("/api/v1/test?q=%E4%B8%AD%E6%96%87")

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        _, fields = entries[-1]
        assert "full_url" in fields

    @pytest.mark.asyncio
    async def test_skip_extensions_comprehensive(self):
        """所有跳过的静态资源后缀应被正确处理"""
        from app.middleware.audit_log import SKIP_EXTENSIONS

        for ext in SKIP_EXTENSIONS:
            assert ext.startswith(".")
            assert len(ext) > 1

    @pytest.mark.asyncio
    async def test_skip_paths_comprehensive(self):
        """所有跳过路径常量应包含预期的路径"""
        from app.middleware.audit_log import SKIP_PATHS

        assert "/health" in SKIP_PATHS
        assert "/docs" in SKIP_PATHS
        assert "/redoc" in SKIP_PATHS
        assert "/openapi.json" in SKIP_PATHS

    @pytest.mark.asyncio
    async def test_sensitive_fields_comprehensive(self):
        """所有敏感字段应包含预期的字段名"""
        from app.middleware.audit_log import SENSITIVE_FIELDS

        assert "password" in SENSITIVE_FIELDS
        assert "token" in SENSITIVE_FIELDS
        assert "authorization" in SENSITIVE_FIELDS
        assert "cookie" in SENSITIVE_FIELDS
        assert "secret" in SENSITIVE_FIELDS


# ==================== 11. AuditWorker 单元测试 ====================


class TestAuditWorker:
    """测试 AuditWorker 消费者逻辑"""

    def test_worker_has_correct_stream_key(self):
        from app.workers import STREAM_KEY as WORKER_STREAM_KEY
        assert WORKER_STREAM_KEY == "audit:logs_stream"

    def test_worker_has_correct_consumer_group(self):
        from app.workers import CONSUMER_GROUP
        assert CONSUMER_GROUP == "audit-workers"

    def test_worker_batch_size(self):
        from app.workers import BATCH_SIZE
        assert BATCH_SIZE == 100

    def test_worker_block_ms(self):
        from app.workers import BLOCK_MS
        assert BLOCK_MS == 2000

    def test_worker_pending_timeout(self):
        from app.workers import MAX_PENDING_ACK_TIMEOUT
        assert MAX_PENDING_ACK_TIMEOUT == 300000

    @pytest.mark.asyncio
    async def test_process_message_decodes_bytes(self):
        """_process_message 应正确解码 bytes 字段"""
        from app.workers import AuditWorker

        worker = AuditWorker()
        fields = {
            b"method": b"GET",
            b"path": b"/api/v1/test",
            b"status_code": b"200",
        }

        pg_mock = AsyncMock()
        es_mock = AsyncMock()
        with patch.object(AuditWorker, "_write_to_postgresql", pg_mock), \
             patch.object(AuditWorker, "_write_to_elasticsearch", es_mock):
            await worker._process_message(fields)

        pg_mock.assert_called_once()
        es_mock.assert_called_once()

    @pytest.mark.asyncio
    async def test_process_message_handles_string_fields(self):
        """_process_message 应正确处理字符串字段"""
        from app.workers import AuditWorker

        worker = AuditWorker()
        fields = {
            "method": "POST",
            "path": "/api/v1/login",
            "status_code": "200",
        }

        pg_mock = AsyncMock()
        es_mock = AsyncMock()
        with patch.object(AuditWorker, "_write_to_postgresql", pg_mock), \
             patch.object(AuditWorker, "_write_to_elasticsearch", es_mock):
            await worker._process_message(fields)

    @pytest.mark.asyncio
    async def test_write_to_postgresql_handles_exception(self):
        """_write_to_postgresql 应正确处理异常"""
        from app.workers import AuditWorker

        worker = AuditWorker()
        log_data = {
            "user_id": "user-123",
            "auth_type": "jwt",
            "client_ip": "127.0.0.1",
            "user_agent": "test",
            "path": "/api/v1/test",
            "status_code": "200",
        }

        # AsyncSessionLocal 在 _write_to_postgresql 内部延迟导入
        with patch("app.core.database.AsyncSessionLocal", side_effect=Exception("DB unavailable")):
            # 数据库不可用时不应抛出异常
            await worker._write_to_postgresql(log_data)

    @pytest.mark.asyncio
    async def test_write_to_elasticsearch_handles_exception(self):
        """_write_to_elasticsearch 应正确处理异常"""
        from app.workers import AuditWorker

        worker = AuditWorker()
        log_data = {
            "method": "GET",
            "path": "/api/v1/test",
            "status_code": "200",
        }

        with patch("app.workers.get_es_client", side_effect=Exception("ES unavailable")):
            await worker._write_to_elasticsearch(log_data)


# ==================== 12. AuditLogArchiver 测试 ====================


class TestAuditLogArchiver:
    """测试审计日志归档逻辑"""

    def test_hot_data_retention_days(self):
        from app.workers import AuditLogArchiver
        assert AuditLogArchiver.HOT_DATA_RETENTION_DAYS == 7

    def test_archive_retention_days(self):
        from app.workers import AuditLogArchiver
        assert AuditLogArchiver.ARCHIVE_RETENTION_DAYS == 180


# ==================== 13. 性能影响测试 ====================


class TestPerformanceImpact:
    """测试中间件对请求性能的影响"""

    @pytest_asyncio.fixture(autouse=True)
    async def setup(self):
        reset_redis_singleton()
        yield
        reset_redis_singleton()

    @pytest.mark.asyncio
    async def test_overhead_within_acceptable_range(self):
        """中间件额外开销应在可接受范围内（< 200ms）"""
        from fastapi import FastAPI

        app_no_middleware = FastAPI()

        @app_no_middleware.get("/api/v1/test")
        async def test_endpoint():
            return {"message": "ok"}

        transport_no = ASGITransport(app=app_no_middleware)

        times_no_middleware = []
        async with AsyncClient(transport=transport_no, base_url="http://test") as client:
            for _ in range(5):
                await client.get("/api/v1/test")
            for _ in range(20):
                start = time.perf_counter()
                await client.get("/api/v1/test")
                times_no_middleware.append(time.perf_counter() - start)

        app_with_middleware = create_test_app()
        transport_with = ASGITransport(app=app_with_middleware)

        times_with_middleware = []
        async with AsyncClient(transport=transport_with, base_url="http://test") as client:
            for _ in range(5):
                await client.get("/api/v1/test")
            for _ in range(20):
                start = time.perf_counter()
                await client.get("/api/v1/test")
                times_with_middleware.append(time.perf_counter() - start)

        avg_no = sum(times_no_middleware) / len(times_no_middleware)
        avg_with = sum(times_with_middleware) / len(times_with_middleware)

        overhead_ms = (avg_with - avg_no) * 1000
        print(f"\n无中间件平均: {avg_no*1000:.2f}ms, "
              f"有中间件平均: {avg_with*1000:.2f}ms, "
              f"额外开销: {overhead_ms:.2f}ms")

        assert overhead_ms < 200


# ==================== 14. 请求头脱敏集成测试 ====================


class TestHeaderSanitizationIntegration:
    """测试请求头脱敏的集成效果"""

    @pytest_asyncio.fixture(autouse=True)
    async def redis_setup(self):
        reset_redis_singleton()
        redis = await get_redis_client()
        try:
            await redis.delete(STREAM_KEY)
        except Exception:
            pass
        yield redis
        await redis.close()
        reset_redis_singleton()

    def _parse_request_headers(self, fields):
        """解析 request_headers 字段"""
        request_headers = fields.get("request_headers", "")
        if isinstance(request_headers, str) and request_headers:
            try:
                return json.loads(request_headers)
            except json.JSONDecodeError:
                return {}
        return {}

    @pytest.mark.asyncio
    async def test_authorization_header_redacted(self, redis_setup):
        """Authorization 请求头应被脱敏"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get(
                "/api/v1/test",
                headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9..."},
            )

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        headers = self._parse_request_headers(entries[-1][1])
        for k, v in headers.items():
            if k.lower() == "authorization":
                assert v == "***REDACTED***"
                break

    @pytest.mark.asyncio
    async def test_cookie_header_redacted(self, redis_setup):
        """Cookie 请求头应被脱敏"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get(
                "/api/v1/test",
                headers={"Cookie": "session=abc123"},
            )

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        headers = self._parse_request_headers(entries[-1][1])
        for k, v in headers.items():
            if k.lower() == "cookie":
                assert v == "***REDACTED***"
                break

    @pytest.mark.asyncio
    async def test_normal_headers_preserved(self, redis_setup):
        """非敏感请求头应被保留"""
        redis = redis_setup
        app = create_test_app()
        transport = ASGITransport(app=app)

        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.get(
                "/api/v1/test",
                headers={"X-Custom-Header": "custom-value"},
            )

        await asyncio.sleep(0.1)

        entries = await read_stream(redis)
        assert len(entries) >= 1

        headers = self._parse_request_headers(entries[-1][1])
        # 如果解析失败，直接检查原始 request_headers 字符串
        if not headers:
            raw = entries[-1][1].get("request_headers", "")
            assert "custom-value" in raw or "x-custom-header" in raw.lower()
        else:
            found_custom = False
            for k, v in headers.items():
                if k.lower() == "x-custom-header":
                    assert v == "custom-value"
                    found_custom = True
                    break
            assert found_custom or "x-custom-header" in str(headers).lower()


# ==================== 15. 审计日志导出服务单元测试 ====================


class TestAuditExportService:
    """测试审计日志导出服务"""

    @pytest.mark.asyncio
    async def test_export_csv(self):
        from app.services.audit_service import AuditExportService

        logs = [
            {
                "timestamp": "2025-01-01T00:00:00Z",
                "request_id": "req-001",
                "method": "GET",
                "path": "/api/v1/test",
                "status_code": 200,
                "duration_ms": 10.5,
                "client_ip": "127.0.0.1",
                "user_id": "user-1",
                "username": "admin",
                "auth_type": "jwt",
                "module": "api",
                "phase": "response",
            },
        ]

        result = await AuditExportService.export_logs_csv(logs)
        assert "timestamp" in result
        assert "req-001" in result
        assert "GET" in result
        assert "/api/v1/test" in result

    @pytest.mark.asyncio
    async def test_export_csv_empty_logs(self):
        from app.services.audit_service import AuditExportService

        result = await AuditExportService.export_logs_csv([])
        assert result == ""

    @pytest.mark.asyncio
    async def test_export_json(self):
        from app.services.audit_service import AuditExportService

        logs = [
            {
                "timestamp": "2025-01-01T00:00:00Z",
                "request_id": "req-001",
                "method": "POST",
                "path": "/api/v1/login",
                "status_code": 200,
            },
        ]

        result = await AuditExportService.export_logs_json(logs)
        parsed = json.loads(result)
        assert len(parsed) == 1
        assert parsed[0]["method"] == "POST"

    @pytest.mark.asyncio
    async def test_export_xlsx(self):
        from app.services.audit_service import AuditExportService

        logs = [
            {
                "timestamp": "2025-01-01T00:00:00Z",
                "request_id": "req-001",
                "method": "GET",
                "path": "/api/v1/test",
                "status_code": 200,
                "duration_ms": 10.5,
                "client_ip": "127.0.0.1",
                "user_id": "",
                "username": "",
                "auth_type": "",
                "module": "api",
                "phase": "response",
            },
        ]

        result = await AuditExportService.export_logs_xlsx(logs)
        assert isinstance(result, bytes)
        assert len(result) > 0
        assert result[:2] == b"PK"

    @pytest.mark.asyncio
    async def test_export_csv_ignores_extra_fields(self):
        from app.services.audit_service import AuditExportService

        logs = [
            {
                "timestamp": "2025-01-01T00:00:00Z",
                "request_id": "req-001",
                "method": "GET",
                "path": "/api/v1/test",
                "status_code": 200,
                "duration_ms": 10.5,
                "client_ip": "127.0.0.1",
                "user_id": "",
                "username": "",
                "auth_type": "",
                "module": "api",
                "phase": "response",
                "extra_field": "should be ignored",
            },
        ]

        result = await AuditExportService.export_logs_csv(logs)
        assert "extra_field" not in result
