"""创建初始管理员账号"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.admin import AdminUser
from sqlalchemy import select


async def create_admin(username: str = "admin", password: str = "admin123"):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(AdminUser).where(AdminUser.username == username)
        )
        if result.scalar_one_or_none():
            print(f"Admin user '{username}' already exists.")
            return

        admin = AdminUser(
            username=username,
            hashed_password=get_password_hash(password),
            email="admin@example.com",
            is_active=True,
            is_superuser=True,
        )
        session.add(admin)
        await session.commit()
        print(f"Admin user '{username}' created. Password: {password}")


if __name__ == "__main__":
    username = sys.argv[1] if len(sys.argv) > 1 else "admin"
    password = sys.argv[2] if len(sys.argv) > 2 else "admin123"
    asyncio.run(create_admin(username, password))
