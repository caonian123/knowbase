from sqladmin import Admin
from fastapi import FastAPI

from app.core.config import settings
from app.core.database import engine
from app.admin.auth import AdminAuth
from app.admin.views import (
    AdminUserView, AdminRoleView, AdminPermissionView,
    AdminMenuView, AdminOperationLogView,
    UserView, RemoteUrlView, ApiWorkflowView, BizRoleView,
    DepartmentView, ContactView,
)


def setup_admin(app: FastAPI) -> Admin:
    """初始化并配置 Admin 后台"""
    authentication_backend = AdminAuth(secret_key=settings.SECRET_KEY)

    admin = Admin(
        app,
        engine,
        title="昆仑智能体管理后台",
        authentication_backend=authentication_backend,
    )

    # 系统管理
    admin.add_view(AdminUserView)
    admin.add_view(AdminRoleView)
    admin.add_view(AdminPermissionView)
    admin.add_view(AdminMenuView)
    admin.add_view(AdminOperationLogView)

    # 业务管理
    admin.add_view(UserView)
    admin.add_view(BizRoleView)
    admin.add_view(RemoteUrlView)
    admin.add_view(ApiWorkflowView)

    # 通讯录
    admin.add_view(DepartmentView)
    admin.add_view(ContactView)

    return admin
