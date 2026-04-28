"""测试登录功能"""
import asyncio
import sys
import json
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))


async def test_login():
    """测试登录功能"""
    base_url = "http://localhost:8000"
    
    async with httpx.AsyncClient() as client:
        # 1. 获取验证码
        print("=== Step 1: 获取验证码 ===")
        response = await client.get(f"{base_url}/api/v1/captcha/")
        print(f"Status: {response.status_code}")
        
        captcha_data = response.json()
        if captcha_data["code"] == 0:
            captcha_id = captcha_data["data"]["captcha_id"]
            print(f"Captcha ID: {captcha_id}")
        else:
            print("获取验证码失败！")
            return
        
        # 从数据库读取验证码
        from app.core.database import AsyncSessionLocal
        from app.repositories.captcha_repository import CaptchaRepository
        
        async with AsyncSessionLocal() as session:
            repo = CaptchaRepository(session)
            captcha = await repo.get_by_id(captcha_id)
            if captcha:
                captcha_code = captcha.code
                print(f"验证码 Code: {captcha_code}")
        
        if captcha_code:
            # 尝试登录
            login_data = {
                "username": "admin",
                "password": "admin123",
                "captchaId": captcha_id,
                "captcha": captcha_code
            }
            
            print(f"\n登录请求: {json.dumps(login_data, indent=2)}")
            response = await client.post(f"{base_url}/api/v1/auth/login", json=login_data)
            print(f"\n登录响应状态: {response.status_code}")
            
            try:
                result = response.json()
                print(f"登录响应: {json.dumps(result, indent=2)}")
                
                if result.get("code") == 0:
                    print("\n✅ 登录成功！")
                    return True
                else:
                    print(f"\n❌ 登录失败: {result}")
                    return False
            except Exception as e:
                print(f"解析响应失败: {e}")
                print(f"响应原始内容: {response.text}")
                return False


if __name__ == "__main__":
    asyncio.run(test_login())
