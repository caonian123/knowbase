from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from starlette.responses import RedirectResponse
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import verify_password
from app.models.admin import AdminUser


class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(AdminUser).where(
                    AdminUser.username == username,
                    AdminUser.is_active == True,
                )
            )
            user = result.scalar_one_or_none()

            if user:
                try:
                    if verify_password(password, user.hashed_password):
                        request.session.update({
                            "admin_user_id": user.id,
                            "admin_username": user.username,
                            "admin_is_superuser": user.is_superuser,
                        })
                        return True
                except Exception:
                    # 哈希格式无效（非 bcrypt），跳过
                    pass
        return False

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> RedirectResponse | bool:
        user_id = request.session.get("admin_user_id")
        if not user_id:
            return RedirectResponse(request.url_for("admin:login"), status_code=302)
        return True
