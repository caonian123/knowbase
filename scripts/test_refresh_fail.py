"""测试刷新 token 失败的情况"""
import asyncio
import sys
import json
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))


async def test_refresh_fail():
    """测试无效的 refresh token"""
    base_url = "http://localhost:8000"
    
    async with httpx.AsyncClient() as client:
        print("=== 测试无效的 Refresh Token ===")
        
        invalid_refresh_token = "invalid_token_12345"
        
        refresh_data = {
            "refreshToken": invalid_refresh_token
        }
        
        refresh_response = await client.post(f"{base_url}/api/v1/auth/refresh", json=refresh_data)
        print(f"刷新响应状态: {refresh_response.status_code}")
        
        print(f"\n响应头: {dict(refresh_response.headers)}")
        
        try:
            refresh_result = refresh_response.json()
            print(f"刷新响应: {json.dumps(refresh_result, indent=2)}")
        except Exception as e:
            print(f"解析响应失败: {e}")
            print(f"响应原始内容: {refresh_response.text}")


if __name__ == "__main__":
    asyncio.run(test_refresh_fail())
