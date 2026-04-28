"""测试刷新 token 功能"""
import asyncio
import sys
import json
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))


async def test_refresh_token():
    """测试刷新 token 功能"""
    base_url = "http://localhost:8000"
    
    async with httpx.AsyncClient() as client:
        # 1. 先登录，获取 token
        print("=== Step 1: 登录 ===")
        
        # 获取验证码
        captcha_response = await client.get(f"{base_url}/api/v1/captcha/")
        captcha_data = captcha_response.json()
        captcha_id = captcha_data["data"]["captcha_id"]
        
        # 从数据库读取验证码
        from app.core.database import AsyncSessionLocal
        from app.repositories.captcha_repository import CaptchaRepository
        async with AsyncSessionLocal() as session:
            repo = CaptchaRepository(session)
            captcha = await repo.get_by_id(captcha_id)
            captcha_code = captcha.code
        
        # 登录
        login_data = {
            "username": "admin",
            "password": "admin123",
            "captchaId": captcha_id,
            "captcha": captcha_code
        }
        
        login_response = await client.post(f"{base_url}/api/v1/auth/login", json=login_data)
        login_result = login_response.json()
        print(f"登录结果: {json.dumps(login_result, indent=2)}")
        
        refresh_token = login_result["data"]["refreshToken"]
        print(f"\n获取到的 Refresh Token: {refresh_token}")
        
        # 2. 尝试刷新 token
        print("\n=== Step 2: 刷新 Token ===")
        refresh_data = {
            "refreshToken": refresh_token
        }
        
        refresh_response = await client.post(f"{base_url}/api/v1/auth/refresh", json=refresh_data)
        print(f"刷新响应状态: {refresh_response.status_code}")
        
        try:
            refresh_result = refresh_response.json()
            print(f"刷新响应: {json.dumps(refresh_result, indent=2)}")
        except Exception as e:
            print(f"解析响应失败: {e}")
            print(f"响应原始内容: {refresh_response.text}")
        
        # 3. 解码并检查 token 内容
        print("\n=== Step 3: 解码 Token 查看内容 ===")
        from app.core.security import decode_access_token
        
        access_token = login_result["data"]["token"]
        print("Access Token 解码结果:")
        access_payload = decode_access_token(access_token)
        print(json.dumps(access_payload, indent=2))
        
        print("\nRefresh Token 解码结果:")
        refresh_payload = decode_access_token(refresh_token)
        print(json.dumps(refresh_payload, indent=2))


if __name__ == "__main__":
    asyncio.run(test_refresh_token())
