"""初始化菜单数据

将现有的硬编码菜单数据导入到数据库中
"""
import asyncio
import sys
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.models.menu import Menu
from app.schemas.menu import MenuCreate

# 现有菜单的种子数据
SEED_MENUS = [
    # 网关管理分组
    MenuCreate(
        menu_key="gateway",
        parent_id=None,
        path="/gateway",
        name="网关概览",
        icon="📊",
        component="~/pages/GatewayDashboard",
        permission="*",
        group="gateway",
        sort_order=0,
        enabled=True,
        is_visible=True,
        description="网关管理首页",
    ),
    MenuCreate(
        menu_key="gateway.users",
        parent_id=None,
        path="/gateway/users",
        name="用户管理",
        icon="👥",
        component="~/pages/GatewayUsers",
        permission="user:read",
        group="gateway",
        sort_order=1,
        enabled=True,
        is_visible=True,
        description="用户管理页面",
    ),
    MenuCreate(
        menu_key="gateway.roles",
        parent_id=None,
        path="/gateway/roles",
        name="角色管理",
        icon="🛡️",
        component="~/pages/GatewayRoles",
        permission="role:read",
        group="gateway",
        sort_order=2,
        enabled=True,
        is_visible=True,
        description="角色管理页面",
    ),
    MenuCreate(
        menu_key="gateway.organizations",
        parent_id=None,
        path="/gateway/organizations",
        name="组织机构",
        icon="🏢",
        component="~/pages/GatewayOrganizations",
        permission="org:read",
        group="gateway",
        sort_order=3,
        enabled=True,
        is_visible=True,
        description="组织机构管理页面",
    ),
    MenuCreate(
        menu_key="gateway.api-keys",
        parent_id=None,
        path="/gateway/api-keys",
        name="API Key",
        icon="🔑",
        component="~/pages/GatewayApiKeys",
        permission="apikey:read",
        group="gateway",
        sort_order=4,
        enabled=True,
        is_visible=True,
        description="API Key管理页面",
    ),
    MenuCreate(
        menu_key="gateway.ip-filter",
        parent_id=None,
        path="/gateway/ip-filter",
        name="黑白名单",
        icon="🚫",
        component="~/pages/GatewayIpFilter",
        permission="ipfilter:read",
        group="gateway",
        sort_order=5,
        enabled=True,
        is_visible=True,
        description="IP黑白名单管理页面",
    ),
    MenuCreate(
        menu_key="gateway.rate-limit",
        parent_id=None,
        path="/gateway/rate-limit",
        name="限流配置",
        icon="⏱️",
        component="~/pages/GatewayRateLimit",
        permission="ratelimit:read",
        group="gateway",
        sort_order=6,
        enabled=True,
        is_visible=True,
        description="限流配置页面",
    ),
    MenuCreate(
        menu_key="gateway.circuit-breaker",
        parent_id=None,
        path="/gateway/circuit-breaker",
        name="熔断器",
        icon="🔌",
        component="~/pages/GatewayCircuitBreaker",
        permission="circuitbreaker:read",
        group="gateway",
        sort_order=7,
        enabled=True,
        is_visible=True,
        description="熔断器配置页面",
    ),
    MenuCreate(
        menu_key="gateway.fallback",
        parent_id=None,
        path="/gateway/fallback",
        name="降级配置",
        icon="🔄",
        component="~/pages/GatewayFallback",
        permission="fallback:read",
        group="gateway",
        sort_order=8,
        enabled=True,
        is_visible=True,
        description="降级配置页面",
    ),
    MenuCreate(
        menu_key="gateway.routing",
        parent_id=None,
        path="/gateway/routing",
        name="路由配置",
        icon="🔀",
        component="~/pages/GatewayRouting",
        permission="routing:read",
        group="gateway",
        sort_order=9,
        enabled=True,
        is_visible=True,
        description="路由配置页面",
    ),
    MenuCreate(
        menu_key="gateway.nodes",
        parent_id=None,
        path="/gateway/nodes",
        name="服务节点",
        icon="🖥️",
        component="~/pages/GatewayServiceNodes",
        permission="node:read",
        group="gateway",
        sort_order=10,
        enabled=True,
        is_visible=True,
        description="服务节点管理页面",
    ),
    MenuCreate(
        menu_key="gateway.canary",
        parent_id=None,
        path="/gateway/canary",
        name="灰度发布",
        icon="🚀",
        component="~/pages/GatewayCanary",
        permission="canary:read",
        group="gateway",
        sort_order=11,
        enabled=True,
        is_visible=True,
        description="灰度发布页面",
    ),
    MenuCreate(
        menu_key="gateway.auth-logs",
        parent_id=None,
        path="/gateway/auth-logs",
        name="认证日志",
        icon="📜",
        component="~/pages/GatewayAuthLogs",
        permission="authlog:read",
        group="gateway",
        sort_order=12,
        enabled=True,
        is_visible=True,
        description="认证日志页面",
    ),
    MenuCreate(
        menu_key="gateway.audit-logs",
        parent_id=None,
        path="/gateway/audit-logs",
        name="审计日志",
        icon="📋",
        component="~/pages/GatewayAuditLog",
        permission="audit:read",
        group="phase5",
        sort_order=13,
        enabled=True,
        is_visible=True,
        description="审计日志页面",
    ),
    MenuCreate(
        menu_key="gateway.audit-stats",
        parent_id=None,
        path="/gateway/audit-stats",
        name="统计分析",
        icon="📈",
        component="~/pages/GatewayAuditStats",
        permission="audit:read",
        group="phase5",
        sort_order=14,
        enabled=True,
        is_visible=True,
        description="统计分析页面",
    ),
    MenuCreate(
        menu_key="gateway.monitoring",
        parent_id=None,
        path="/gateway/monitoring",
        name="监控仪表盘",
        icon="📡",
        component="~/pages/GatewayMonitoring",
        permission="monitoring:read",
        group="phase6",
        sort_order=15,
        enabled=True,
        is_visible=True,
        description="监控仪表盘页面",
    ),
    MenuCreate(
        menu_key="gateway.menus",
        parent_id=None,
        path="/gateway/menus",
        name="菜单管理",
        icon="📑",
        component="~/pages/GatewayMenus",
        permission="gateway:admin",
        group="gateway",
        sort_order=16,
        enabled=True,
        is_visible=True,
        description="菜单管理页面",
    ),
]


async def seed_menus(overwrite: bool = False):
    """初始化菜单数据"""
    async with AsyncSessionLocal() as session:
        print("开始初始化菜单数据...")

        created_count = 0
        updated_count = 0
        skipped_count = 0

        for menu_data in SEED_MENUS:
            # 检查是否已存在
            from sqlalchemy import select
            result = await session.execute(
                select(Menu).where(Menu.menu_key == menu_data.menu_key)
            )
            existing = result.scalar_one_or_none()

            if existing:
                if overwrite:
                    # 更新
                    for key, value in menu_data.model_dump(exclude_unset=True).items():
                        setattr(existing, key, value)
                    updated_count += 1
                    print(f"  更新菜单: {menu_data.menu_key}")
                else:
                    skipped_count += 1
                    print(f"  跳过菜单: {menu_data.menu_key} (已存在)")
            else:
                # 创建
                menu = Menu(**menu_data.model_dump())
                session.add(menu)
                created_count += 1
                print(f"  创建菜单: {menu_data.menu_key}")

        await session.commit()

        print("\n" + "=" * 50)
        print(f"初始化完成！")
        print(f"  创建: {created_count}")
        print(f"  更新: {updated_count}")
        print(f"  跳过: {skipped_count}")
        print("=" * 50)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="初始化菜单数据")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="是否覆盖已存在的菜单",
    )
    args = parser.parse_args()

    asyncio.run(seed_menus(overwrite=args.overwrite))
