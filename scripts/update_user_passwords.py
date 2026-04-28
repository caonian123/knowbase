"""更新数据库中所有用户的密码为加密版本"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from sqlalchemy import select


async def update_user_passwords():
    """更新数据库中的用户密码为加密密码"""
    async with AsyncSessionLocal() as session:
        # 获取所有用户
        result = await session.execute(select(User))
        users = result.scalars().all()
        
        updated_count = 0
        
        for user in users:
            # 检查密码是否已经是 bcrypt 哈希值（以 $2b$ 开头）
            if not user.password.startswith("$2b$"):
                # 根据已知的明文密码映射
                plain_password_map = {
                    "admin": "admin123",
                    "demo": "123456",
                    "testuser3": "test",
                }
                
                if user.username in plain_password_map:
                    plain_pwd = plain_password_map[user.username]
                    user.password = get_password_hash(plain_pwd)
                    print(f"Updated user: {user.username} - password encrypted")
                    updated_count += 1
                else:
                    # 如果不知道密码，默认设置一个默认密码
                    user.password = get_password_hash("123456")
                    print(f"Updated user: {user.username} - set to default password")
                    updated_count += 1
        
        await session.commit()
        print(f"\nTotal users updated: {updated_count}/{len(users)}")


if __name__ == "__main__":
    asyncio.run(update_user_passwords())
