#!/usr/bin/env python3
"""配置代理路由规则并测试
流程: 登录获取token → 创建服务节点 → 创建路由规则 → 测试代理请求
"""
import asyncio
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))

BASE_URL = "http://localhost:8000"


async def login(client: httpx.AsyncClient) -> str | None:
    """登录并返回 JWT token"""
    # 1. 获取验证码
    resp = await client.get(f"{BASE_URL}/api/v1/captcha")
    captcha_data = resp.json()
    if captcha_data.get("code") != 0:
        print(f"❌ 获取验证码失败: {captcha_data}")
        return None

    captcha_id = captcha_data["data"]["captchaId"]
    print(f"✅ 获取验证码成功, captcha_id: {captcha_id}")

    # 2. 从数据库读取验证码（测试环境专用）
    from app.core.database import AsyncSessionLocal
    from app.repositories.captcha_repository import CaptchaRepository

    captcha_code = None
    async with AsyncSessionLocal() as session:
        repo = CaptchaRepository(session)
        captcha = await repo.get_by_id(captcha_id)
        if captcha:
            captcha_code = captcha.code

    if not captcha_code:
        print("❌ 无法获取验证码")
        return None

    # 3. 登录
    login_resp = await client.post(
        f"{BASE_URL}/api/v1/auth/login",
        json={
            "username": "admin",
            "password": "admin123",
            "captchaId": captcha_id,
            "captcha": captcha_code,
        },
    )
    login_result = login_resp.json()
    token = login_result.get("token")
    if not token:
        print(f"❌ 登录失败: {json.dumps(login_result, ensure_ascii=False, indent=2)}")
        return None

    username = login_result.get("user", {}).get("username", "unknown")
    print(f"✅ 登录成功, user: {username}, token: {token[:30]}...")
    return token


def auth_headers(token: str) -> dict:
    """构建带认证的请求头"""
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


async def create_service_node(client: httpx.AsyncClient, token: str) -> bool:
    """创建服务节点 — 指向上游服务地址"""
    node_data = {
        "node_id": "local-backend-1",
        "service_name": "backend-service",
        "address": "http://127.0.0.1:8000",
        "weight": 1,
        "is_enabled": True,
        "health_check_config": {
            "type": "http",
            "endpoint": "/health",
            "method": "GET",
            "expected_status": [200],
            "timeout": 5,
        },
        "exclusion_rules": [
            {"type": "consecutive_failures", "threshold": 3},
        ],
    }

    print(f"\n{'=' * 60}")
    print(f"创建服务节点: {node_data['node_id']} → {node_data['address']}")
    print(f"{'=' * 60}")

    try:
        resp = await client.post(
            f"{BASE_URL}/api/v1/gateway/routing/nodes",
            json=node_data,
            headers=auth_headers(token),
            timeout=60.0,
        )
    except httpx.TimeoutException:
        print("❌ 请求超时（60s）")
        return False
    except httpx.ConnectError as e:
        print(f"❌ 连接失败: {e}")
        return False

    result = resp.json()

    if resp.status_code in (200, 201):
        print(f"✅ 服务节点创建成功")
        return True
    elif "已存在" in str(result):
        print(f"⚠️ 服务节点已存在，跳过")
        return True
    else:
        print(f"❌ 创建服务节点失败: {resp.status_code}")
        print(f"   响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
        return False


async def create_routing_config(client: httpx.AsyncClient, token: str) -> bool:
    """创建路由规则 — 匹配 /api/v1/proxy/ 前缀并转发"""
    route_data = {
        "route_id": "backend-proxy-route",
        "name": "后端服务代理路由",
        "description": "将 /api/v1/proxy/ 前缀的请求代理到后端服务",
        "match_config": {
            "path": "/api/v1/proxy/",
            "path_type": "prefix",
        },
        "target_config": {
            "service": "backend-service",
            "load_balancer": "weighted_round_robin",
        },
        "priority": 0,
        "weight": 1,
        "enabled": True,
    }

    print(f"\n{'=' * 60}")
    print(f"创建路由规则: {route_data['route_id']}")
    print(f"  匹配: {route_data['match_config']['path_type']} {route_data['match_config']['path']}")
    print(f"  转发: service={route_data['target_config']['service']}")
    print(f"{'=' * 60}")

    try:
        resp = await client.post(
            f"{BASE_URL}/api/v1/gateway/routing/configs",
            json=route_data,
            headers=auth_headers(token),
            timeout=60.0,
        )
    except httpx.TimeoutException:
        print("❌ 请求超时（60s）")
        return False
    except httpx.ConnectError as e:
        print(f"❌ 连接失败: {e}")
        return False

    result = resp.json()

    if resp.status_code in (200, 201):
        print(f"✅ 路由规则创建成功")
        return True
    elif "已存在" in str(result):
        print(f"⚠️ 路由规则已存在，跳过")
        return True
    else:
        print(f"❌ 创建路由规则失败: {resp.status_code}")
        print(f"   响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
        return False


async def test_proxy_conversation(client: httpx.AsyncClient, token: str):
    """测试代理路由 GET /api/v1/proxy/conversation?page=1&limit=20"""
    url = f"{BASE_URL}/api/v1/proxy/conversation"
    params = {"page": "1", "limit": "20"}
    headers = auth_headers(token)

    print(f"\n{'=' * 60}")
    print(f"测试代理请求: GET {url}")
    print(f"参数: {params}")
    print(f"{'=' * 60}")

    try:
        resp = await client.get(url, params=params, headers=headers, timeout=30.0)
    except httpx.ConnectError as e:
        print(f"❌ 连接失败: {e}")
        return
    except httpx.TimeoutException:
        print("❌ 请求超时")
        return

    print(f"\n响应状态码: {resp.status_code}")
    print(f"Content-Type: {resp.headers.get('content-type', 'N/A')}")

    try:
        body = resp.json()
        print(f"响应体:\n{json.dumps(body, ensure_ascii=False, indent=2)}")
    except Exception:
        text = resp.text[:500] if resp.text else f"{len(resp.content)} bytes"
        print(f"响应体: {text}")

    # 结果判定
    if resp.status_code == 200:
        print("\n✅ 代理请求成功！")
    elif resp.status_code == 404:
        body = resp.json() if "json" in resp.headers.get("content-type", "") else {}
        if body.get("code") == 400001:
            print("\n⚠️ 无匹配路由 — 路由规则未生效，请检查数据库")
        else:
            print(f"\n⚠️ 404: {body.get('message', 'Not Found')}")
    elif resp.status_code == 503:
        body = resp.json() if "json" in resp.headers.get("content-type", "") else {}
        code = body.get("code")
        if code == 400002:
            print("\n⚠️ 无可用节点 — 服务节点未注册或不健康")
        elif code == 400003:
            print("\n⚠️ 所有节点故障")
        else:
            print(f"\n⚠️ 服务不可用: {body.get('message', '')}")
    elif resp.status_code == 401:
        print("\n⚠️ 认证失败 — token 无效或已过期")
    elif resp.status_code == 403:
        print("\n⚠️ 权限不足 — 需要 gateway:admin 权限")
    else:
        print(f"\n⚠️ 状态码: {resp.status_code}")


async def main():
    print("=" * 60)
    print("代理路由配置与测试脚本")
    print("=" * 60)

    async with httpx.AsyncClient() as client:
        # Step 1: 登录获取 token
        print("\n--- Step 1: 登录 ---")
        token = await login(client)
        if not token:
            print("\n❌ 无法获取 token，终止")
            return

        # Step 2: 创建服务节点
        print("\n--- Step 2: 创建服务节点 ---")
        if not await create_service_node(client, token):
            print("\n❌ 服务节点创建失败，终止")
            return

        # Step 3: 创建路由规则
        print("\n--- Step 3: 创建路由规则 ---")
        if not await create_routing_config(client, token):
            print("\n❌ 路由规则创建失败，终止")
            return

        # Step 4: 测试代理请求
        print("\n--- Step 4: 测试代理请求 ---")
        await test_proxy_conversation(client, token)


if __name__ == "__main__":
    asyncio.run(main())
