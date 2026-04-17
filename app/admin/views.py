from sqladmin import ModelView
from starlette.requests import Request

from app.core.security import get_password_hash
from app.admin.base_view import LoggingModelView
from app.models.user import User
from app.models.remote_url import RemoteUrl
from app.models.api_workflow import ApiWorkflow
from app.models.admin import (
    AdminUser, AdminRole, AdminPermission, AdminMenu, AdminOperationLog,
)


# ==================== 管理员用户 ====================

class AdminUserView(LoggingModelView, model=AdminUser):
    category = "系统管理"
    name = "管理员"
    name_plural = "管理员管理"
    icon = "fa-solid fa-user-shield"

    column_list = [
        AdminUser.id, AdminUser.username, AdminUser.email,
        AdminUser.is_active, AdminUser.is_superuser,
        AdminUser.roles, AdminUser.created_at,
    ]
    column_searchable_list = [AdminUser.username, AdminUser.email]
    column_sortable_list = [AdminUser.id, AdminUser.username, AdminUser.created_at]
    column_default_sort = ("id", True)

    form_excluded_columns = [AdminUser.created_at, AdminUser.updated_at]
    form_widget_args = {"hashed_password": {"type": "password"}}

    column_labels = {
        "id": "ID", "username": "用户名", "email": "邮箱",
        "is_active": "启用", "is_superuser": "超级管理员",
        "roles": "角色", "created_at": "创建时间",
        "hashed_password": "密码",
    }

    async def on_model_change(self, data: dict, model: AdminUser, is_created: bool, request: Request) -> None:
        """创建或编辑时，将明文密码自动转为 bcrypt 哈希"""
        await super().on_model_change(data, model, is_created, request)
        password = data.get("hashed_password", "")
        if password and not password.startswith("$2b$"):
            data["hashed_password"] = get_password_hash(password)


# ==================== 角色管理 ====================

class AdminRoleView(LoggingModelView, model=AdminRole):
    category = "系统管理"
    name = "角色"
    name_plural = "角色管理"
    icon = "fa-solid fa-users-gear"

    column_list = [
        AdminRole.id, AdminRole.name, AdminRole.code,
        AdminRole.is_active, AdminRole.permissions, AdminRole.menus,
        AdminRole.created_at,
    ]
    column_searchable_list = [AdminRole.name, AdminRole.code]
    column_sortable_list = [AdminRole.id, AdminRole.name]

    form_ajax_refs = {
        "users": {
            "fields": ("username", "email"),
            "order_by": "username",
        },
        "permissions": {
            "fields": ("name", "code"),
            "order_by": "name",
        },
        "menus": {
            "fields": ("name",),
            "order_by": "name",
        },
    }

    column_labels = {
        "id": "ID", "name": "角色名称", "code": "角色编码",
        "description": "描述", "is_active": "启用",
        "users": "管理员", "permissions": "权限", "menus": "菜单",
        "created_at": "创建时间",
    }


# ==================== 权限管理 ====================

class AdminPermissionView(LoggingModelView, model=AdminPermission):
    category = "系统管理"
    name = "权限"
    name_plural = "权限管理"
    icon = "fa-solid fa-key"

    column_list = [
        AdminPermission.id, AdminPermission.name,
        AdminPermission.code, AdminPermission.description,
    ]
    column_searchable_list = [AdminPermission.name, AdminPermission.code]
    column_sortable_list = [AdminPermission.id, AdminPermission.name]

    form_ajax_refs = {
        "roles": {
            "fields": ("name", "code"),
            "order_by": "name",
        },
    }

    column_labels = {
        "id": "ID", "name": "权限名称", "code": "权限编码",
        "description": "描述", "roles": "关联角色", "created_at": "创建时间",
    }


# ==================== 菜单管理 ====================

class AdminMenuView(LoggingModelView, model=AdminMenu):
    category = "系统管理"
    name = "菜单"
    name_plural = "菜单管理"
    icon = "fa-solid fa-bars"

    column_list = [
        AdminMenu.id, AdminMenu.name, AdminMenu.icon,
        AdminMenu.path, AdminMenu.parent, AdminMenu.sort_order,
        AdminMenu.is_visible,
    ]
    column_searchable_list = [AdminMenu.name, AdminMenu.path]
    column_sortable_list = [AdminMenu.id, AdminMenu.sort_order]
    column_default_sort = ("sort_order", False)

    form_excluded_columns = ["created_at", "children"]
    column_details_exclude_list = ["children"]

    form_ajax_refs = {
        "parent": {
            "fields": ("name",),
            "order_by": "name",
        },
        "roles": {
            "fields": ("name", "code"),
            "order_by": "name",
        },
    }

    column_labels = {
        "id": "ID", "name": "菜单名称", "icon": "图标",
        "path": "路由路径", "parent": "父菜单", "parent_id": "父菜单",
        "sort_order": "排序", "is_visible": "可见",
        "roles": "关联角色", "children": "子菜单", "created_at": "创建时间",
    }


# ==================== 操作日志 ====================

class AdminOperationLogView(ModelView, model=AdminOperationLog):
    category = "系统管理"
    name = "操作日志"
    name_plural = "操作日志"
    icon = "fa-solid fa-clipboard-list"

    # 只读，不允许创建/编辑/删除
    can_create = False
    can_edit = False
    can_delete = False

    column_list = [
        AdminOperationLog.id, AdminOperationLog.username,
        AdminOperationLog.action, AdminOperationLog.resource,
        AdminOperationLog.detail, AdminOperationLog.ip_address,
        AdminOperationLog.created_at,
    ]
    column_searchable_list = [AdminOperationLog.username, AdminOperationLog.resource, AdminOperationLog.action]
    column_sortable_list = [AdminOperationLog.id, AdminOperationLog.created_at]
    column_default_sort = ("id", True)

    column_labels = {
        "id": "ID", "username": "操作人", "action": "操作类型",
        "resource": "操作资源", "detail": "详情",
        "ip_address": "IP 地址", "created_at": "操作时间",
    }


# ==================== 业务用户 ====================

class UserView(LoggingModelView, model=User):
    category = "业务管理"
    name = "业务用户"
    name_plural = "业务用户管理"
    icon = "fa-solid fa-users"

    column_list = [
        User.id, User.username, User.email,
        User.is_active, User.is_superuser, User.created_at,
    ]
    column_searchable_list = [User.username, User.email]
    column_sortable_list = [User.id, User.username, User.created_at]
    column_default_sort = ("id", True)

    form_excluded_columns = [User.created_at, User.updated_at]
    form_ajax_refs = {
        "biz_roles": {
            "fields": ("name", "code"),
            "order_by": "name",
        },
    }

    column_labels = {
        "id": "ID", "username": "用户名", "email": "邮箱",
        "is_active": "启用", "is_superuser": "超级用户",
        "hashed_password": "密码", "biz_roles": "业务角色",
        "created_at": "创建时间",
    }


# ==================== Remote URL 管理 ====================

class RemoteUrlView(LoggingModelView, model=RemoteUrl):
    category = "系统管理"
    name = "远程地址"
    name_plural = "远程地址管理"
    icon = "fa-solid fa-globe"

    column_list = [
        RemoteUrl.id, RemoteUrl.route_key, RemoteUrl.target_url,
        RemoteUrl.description, RemoteUrl.timeout,
        RemoteUrl.is_active, RemoteUrl.created_at,
    ]
    column_searchable_list = [RemoteUrl.route_key, RemoteUrl.target_url, RemoteUrl.description]
    column_sortable_list = [RemoteUrl.id, RemoteUrl.route_key, RemoteUrl.created_at]
    column_default_sort = ("id", True)

    column_labels = {
        "id": "ID", "route_key": "路由标识", "target_url": "目标地址",
        "description": "描述", "headers": "附加请求头",
        "timeout": "超时(秒)", "is_active": "启用",
        "created_at": "创建时间", "updated_at": "更新时间",
    }


# ==================== 智能体配置管理 ====================

class ApiWorkflowView(LoggingModelView, model=ApiWorkflow):
    category = "业务管理"
    name = "智能体配置"
    name_plural = "智能体配置管理"
    icon = "fa-solid fa-robot"

    column_list = [
        ApiWorkflow.id, ApiWorkflow.flow_name, ApiWorkflow.flow_id,
        ApiWorkflow.flow_desc, ApiWorkflow.bsflow_key, ApiWorkflow.icon,
        ApiWorkflow.is_active, ApiWorkflow.created_at,
    ]
    column_searchable_list = [ApiWorkflow.flow_name, ApiWorkflow.flow_id, ApiWorkflow.bsflow_key]
    column_sortable_list = [ApiWorkflow.id, ApiWorkflow.flow_name, ApiWorkflow.created_at]
    column_default_sort = ("id", True)

    form_include_pk = False
    form_excluded_columns = [ApiWorkflow.created_at, ApiWorkflow.updated_at]
    form_ajax_refs = {
        "biz_roles": {
            "fields": ("name", "code"),
            "order_by": "name",
        },
    }

    # 列表中将图标渲染为缩略图
    column_formatters = {
        ApiWorkflow.icon: lambda m, n: f'<img src="{m.icon}" style="max-height:32px;max-width:32px;">' if m.icon else "",
    }
    column_formatters_detail = {
        ApiWorkflow.icon: lambda m, n: f'<img src="{m.icon}" style="max-height:64px;max-width:64px;">' if m.icon else "",
    }

    column_labels = {
        "id": "ID", "flow_name": "应用名称", "flow_id": "应用ID",
        "flow_desc": "描述", "bsflow_key": "Bisheng工作流",
        "icon": "图标", "is_active": "启用", "biz_roles": "关联角色",
        "created_at": "创建时间", "updated_at": "更新时间",
    }


# ==================== 业务角色管理 ====================

from app.models.biz_role import BizRole


class BizRoleView(LoggingModelView, model=BizRole):
    category = "业务管理"
    name = "业务角色"
    name_plural = "业务角色管理"
    icon = "fa-solid fa-user-tag"

    column_list = [
        BizRole.id, BizRole.name, BizRole.code,
        BizRole.description, BizRole.is_active,
        BizRole.users, BizRole.workflows,
        BizRole.created_at,
    ]
    column_searchable_list = [BizRole.name, BizRole.code]
    column_sortable_list = [BizRole.id, BizRole.name, BizRole.created_at]
    column_default_sort = ("id", True)

    form_include_pk = False
    form_excluded_columns = [BizRole.created_at, BizRole.updated_at]
    form_ajax_refs = {
        "users": {
            "fields": ("username", "email"),
            "order_by": "username",
        },
        "workflows": {
            "fields": ("flow_name", "flow_id"),
            "order_by": "flow_name",
        },
    }

    column_labels = {
        "id": "ID", "name": "角色名称", "code": "角色编码",
        "description": "描述", "is_active": "启用",
        "users": "关联用户", "workflows": "关联智能体",
        "created_at": "创建时间", "updated_at": "更新时间",
    }


# ==================== 部门管理 ====================

from app.models.department import Department


class DepartmentView(LoggingModelView, model=Department):
    category = "业务管理"
    name = "部门"
    name_plural = "组织架构管理"
    icon = "fa-solid fa-sitemap"

    column_list = [
        Department.id, Department.name, Department.parent,
        Department.leader, Department.sort, Department.status,
        Department.created_at,
    ]
    column_searchable_list = [Department.name, Department.leader]
    column_sortable_list = [Department.id, Department.sort, Department.name]
    column_default_sort = ("sort", False)

    form_excluded_columns = [Department.created_at, Department.updated_at, Department.contacts]
    form_ajax_refs = {
        "parent": {
            "fields": ("name",),
            "order_by": "name",
        },
    }

    column_labels = {
        "id": "ID", "name": "部门名称", "parent": "上级部门",
        "parent_id": "上级部门", "company_id": "所属公司",
        "sort": "排序", "leader": "负责人", "status": "状态",
        "children": "子部门", "contacts": "员工",
        "created_at": "创建时间",
    }


# ==================== 通讯录管理 ====================

from app.models.contact import Contact


class ContactView(LoggingModelView, model=Contact):
    category = "业务管理"
    name = "通讯录"
    name_plural = "通讯录管理"
    icon = "fa-solid fa-address-book"

    column_list = [
        Contact.uid, Contact.name, Contact.no, Contact.position,
        Contact.mobile_no, Contact.email, Contact.parse_dept,
        Contact.is_available, Contact.ctime,
    ]
    column_searchable_list = [Contact.name, Contact.no, Contact.mobile_no, Contact.login_name]
    column_sortable_list = [Contact.uid, Contact.name, Contact.ctime]
    column_default_sort = ("uid", True)

    form_columns = [
        Contact.name, Contact.no, Contact.position, Contact.mobile_no,
        Contact.email, Contact.login_name, Contact.memo,
        Contact.department, Contact.is_available, Contact.parse_dept,
    ]
    form_ajax_refs = {
        "department": {
            "fields": ("name",),
            "order_by": "name",
        },
    }

    column_labels = {
        "uid": "UID", "name": "姓名", "no": "工号",
        "position": "职务", "mobile_no": "手机号",
        "email": "邮箱", "parse_dept": "部门",
        "is_available": "在职", "department": "所属部门",
        "login_name": "登录名", "memo": "备注",
        "ctime": "创建时间", "utime": "更新时间",
    }
