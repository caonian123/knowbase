"""测试连续两次刷新 token"""
import asyncio
import sys
import json
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))


async def test_refresh_twice():
    """测试连续两次刷新 token"""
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
        
        refresh_token1 = login_result["data"]["refreshToken"]
        print(f"Refresh Token 1: {refresh_token1}")
        
        # 2. 第一次刷新 token
        print("\n=== Step 2: 第一次刷新 Token ===")
        refresh_data1 = {
            "refreshToken": refresh_token1
        }
        
        refresh_response1 = await client.post(f"{base_url}/api/v1/auth/refresh", json=refresh_data1)
        refresh_result1 = refresh_response1.json()
        print(f"第一次刷新响应: {json.dumps(refresh_result1, indent=2)}")
        
        if refresh_result1.get("code") == 0:
            refresh_token2 = refresh_result1["data"]["refreshToken"]
            print(f"获取到新的 Refresh Token: {refresh_token2}")
            
            # 3. 尝试用旧的 refresh token 再次刷新
            print("\n=== Step 3: 尝试用旧 token 刷新 ===")
            refresh_response2 = await client.post(f"{base_url}/api/v1/auth/refresh", json=refresh_data1)
            print(f"用旧 token 刷新的响应状态: {refresh_response2.status_code}")
            try:
                refresh_result2 = refresh_response2.json()
                print(f"用旧 token 刷新的响应: {json.dumps(refresh_result2, indent=2)}")
            except Exception as e:
                print(f"解析失败: {e}")
                print(f"响应原始内容: {refresh_response2.text}")


if __name__ == "__main__":
    asyncio.run(test_refresh_twice())
