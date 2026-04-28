"""创建测试用户账号（带有正确哈希密码）"""
import asyncio
import sys
from pathlib import Path
import uuid

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from sqlalchemy import select


async def create_test_users():
    async with AsyncSessionLocal() as session:
        # 测试用户 1: admin/admin123
        result = await session.execute(select(User).where(User.username == "admin"))
        if not result.scalar_one_or_none():
            user = User(
                id=str(uuid.uuid4()),
                username="admin",
                password=get_password_hash("admin123"),
                email="admin@example.com",
                role="admin",
                is_active=True,
            )
            session.add(user)
            print("Created test user: admin / admin123")
        else:
            print("User 'admin' already exists")

        # 测试用户 2: demo/123456
        result = await session.execute(select(User).where(User.username == "demo"))
        if not result.scalar_one_or_none():
            user = User(
                id=str(uuid.uuid4()),
                username="demo",
                password=get_password_hash("123456"),
                email="demo@example.com",
                role="user",
                is_active=True,
            )
            session.add(user)
            print("Created test user: demo / 123456")
        else:
            print("User 'demo' already exists")

        await session.commit()


if __name__ == "__main__":
    asyncio.run(create_test_users())
