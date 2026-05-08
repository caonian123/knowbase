"""菜单管理API

提供前端菜单的CRUD、树形查询、权限过滤等功能
"""
import logging
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.models.menu import Menu
from app.schemas.menu import (
    MenuCreate,
    MenuUpdate,
    MenuResponse,
    MenuTreeItem,
    MenuBatchImport,
    MenuMoveRequest,
)
from app.schemas.response import success
from app.services.rbac_service import RBACService

logger = logging.getLogger(__name__)

router = APIRouter()


def _build_menu_tree(menus: List[Menu], parent_id: Optional[int] = None) -> List[MenuTreeItem]:
    """构建菜单树"""
    tree = []
    for menu in menus:
        if menu.parent_id == parent_id:
            item = MenuTreeItem.model_validate(menu)
            item.children = _build_menu_tree(menus, menu.id)
            tree.append(item)
    # 按sort_order排序
    tree.sort(key=lambda x: x.sort_order)
    return tree


def _filter_menus_by_permission(
    menus: List[Menu],
    user_permissions: List[str],
    user_role: Optional[str] = None,
) -> List[Menu]:
    """根据用户权限过滤菜单"""
    # admin 角色拥有所有菜单权限
    if user_role == "admin":
        return menus

    filtered = []
    for menu in menus:
        # 无权限要求的菜单，直接显示
        if not menu.permission or menu.permission == "*":
            filtered.append(menu)
            continue

        # 检查用户是否有该权限
        has_permission = False
        for perm in user_permissions:
            # 精确匹配
            if perm == menu.permission:
                has_permission = True
                break
            # 通配符匹配：user:* 匹配 user:read, user:write 等
            if perm.endswith(":*"):
                prefix = perm[:-1]
                if menu.permission.startswith(prefix):
                    has_permission = True
                    break
            # * 匹配所有权限
            if perm == "*":
                has_permission = True
                break

        if has_permission:
            filtered.append(menu)

    return filtered


def _get_visible_menus(menus: List[Menu]) -> List[Menu]:
    """获取可见且启用的菜单"""
    return [m for m in menus if m.enabled and m.is_visible]


@router.get("/menus/my", response_model=List[MenuTreeItem])
async def get_my_menus(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取当前用户的菜单（权限过滤后，树形结构）"""
    # 获取所有启用的菜单
    query = select(Menu).where(Menu.enabled == True).order_by(Menu.sort_order)
    result = await db.execute(query)
    all_menus = result.scalars().all()

    # 获取用户权限
    rbac_service = RBACService(db)
    user_permissions = await rbac_service.get_user_permissions(current_user.id)

    # 过滤菜单
    filtered_menus = _filter_menus_by_permission(
        all_menus,
        list(user_permissions),
        getattr(current_user, "role", None),
    )

    # 获取可见菜单
    visible_menus = _get_visible_menus(filtered_menus)

    # 构建树形结构
    return _build_menu_tree(visible_menus)


@router.get("/menus", response_model=List[MenuTreeItem])
async def list_menus(
    include_disabled: bool = Query(False, description="是否包含禁用的菜单"),
    flat: bool = Query(False, description="是否返回扁平结构而非树形"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("gateway:admin")),
):
    """获取菜单列表（树形）"""
    query = select(Menu)
    if not include_disabled:
        query = query.where(Menu.enabled == True)
    query = query.order_by(Menu.sort_order)

    result = await db.execute(query)
    menus = result.scalars().all()

    if flat:
        return [MenuResponse.model_validate(m) for m in menus]
    return _build_menu_tree(menus)


@router.get("/menus/{menu_key}")
async def get_menu(
    menu_key: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("gateway:admin")),
):
    """获取单个菜单详情"""
    result = await db.execute(
        select(Menu).where(Menu.menu_key == menu_key)
    )
    menu = result.scalar_one_or_none()
    if not menu:
        raise HTTPException(status_code=404, detail="菜单不存在")
    return MenuResponse.model_validate(menu)


@router.post("/menus")
async def create_menu(
    data: MenuCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("gateway:admin")),
):
    """创建菜单"""
    # 检查 menu_key 唯一性
    existing = await db.execute(
        select(Menu).where(Menu.menu_key == data.menu_key)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="菜单标识已存在")

    # 检查 parent_id 是否存在
    if data.parent_id is not None:
        parent = await db.execute(
            select(Menu).where(Menu.id == data.parent_id)
        )
        if not parent.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="父菜单不存在")

    menu = Menu(**data.model_dump())
    db.add(menu)
    await db.commit()
    await db.refresh(menu)

    return success(
        message="菜单已创建",
        data=MenuResponse.model_validate(menu).model_dump(),
    )


@router.put("/menus/{menu_key}")
async def update_menu(
    menu_key: str,
    data: MenuUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("gateway:admin")),
):
    """更新菜单"""
    result = await db.execute(
        select(Menu).where(Menu.menu_key == menu_key)
    )
    menu = result.scalar_one_or_none()
    if not menu:
        raise HTTPException(status_code=404, detail="菜单不存在")

    # 检查 parent_id 是否存在
    if data.parent_id is not None and data.parent_id != menu.parent_id:
        if data.parent_id == menu.id:
            raise HTTPException(status_code=400, detail="不能将自己设为父菜单")
        parent = await db.execute(
            select(Menu).where(Menu.id == data.parent_id)
        )
        if not parent.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="父菜单不存在")

    # 更新字段
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(menu, key, value)

    await db.commit()
    await db.refresh(menu)

    return success(
        message="菜单已更新",
        data=MenuResponse.model_validate(menu).model_dump(),
    )


@router.delete("/menus/{menu_key}")
async def delete_menu(
    menu_key: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("gateway:admin")),
):
    """删除菜单（级联删除子菜单）"""
    result = await db.execute(
        select(Menu).where(Menu.menu_key == menu_key)
    )
    menu = result.scalar_one_or_none()
    if not menu:
        raise HTTPException(status_code=404, detail="菜单不存在")

    await db.delete(menu)
    await db.commit()

    return success(message="菜单已删除")


@router.post("/menus/batch")
async def batch_import_menus(
    data: MenuBatchImport,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("gateway:admin")),
):
    """批量导入菜单"""
    created_count = 0
    updated_count = 0
    skipped_count = 0
    errors = []

    for menu_data in data.menus:
        try:
            existing = await db.execute(
                select(Menu).where(Menu.menu_key == menu_data.menu_key)
            )
            existing_menu = existing.scalar_one_or_none()

            if existing_menu:
                if data.overwrite:
                    # 更新现有菜单
                    update_data = menu_data.model_dump(exclude_unset=True)
                    for key, value in update_data.items():
                        setattr(existing_menu, key, value)
                    updated_count += 1
                else:
                    skipped_count += 1
            else:
                # 创建新菜单
                menu = Menu(**menu_data.model_dump())
                db.add(menu)
                created_count += 1
        except Exception as e:
            errors.append({
                "menu_key": menu_data.menu_key,
                "error": str(e),
            })

    await db.commit()

    return success(
        message="批量导入完成",
        data={
            "created": created_count,
            "updated": updated_count,
            "skipped": skipped_count,
            "errors": errors,
        },
    )


@router.post("/menus/{menu_key}/move")
async def move_menu(
    menu_key: str,
    data: MenuMoveRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("gateway:admin")),
):
    """移动菜单（改变父菜单或排序位置）"""
    result = await db.execute(
        select(Menu).where(Menu.menu_key == menu_key)
    )
    menu = result.scalar_one_or_none()
    if not menu:
        raise HTTPException(status_code=404, detail="菜单不存在")

    # 检查是否形成循环引用
    if data.new_parent_id is not None:
        if data.new_parent_id == menu.id:
            raise HTTPException(status_code=400, detail="不能将自己设为父菜单")

        # 检查是否将子菜单设为父菜单
        async def check_cycle(parent_id: int) -> bool:
            """检查是否形成循环"""
            if parent_id == menu.id:
                return True
            child = await db.execute(
                select(Menu).where(Menu.id == parent_id)
            )
            child_menu = child.scalar_one_or_none()
            if not child_menu or not child_menu.parent_id:
                return False
            return await check_cycle(child_menu.parent_id)

        if await check_cycle(data.new_parent_id):
            raise HTTPException(status_code=400, detail="不能形成循环引用")

    # 更新父菜单
    menu.parent_id = data.new_parent_id

    # 重新排序同一父菜单下的所有菜单
    query = select(Menu).where(Menu.parent_id == data.new_parent_id).order_by(Menu.sort_order)
    result = await db.execute(query)
    siblings = list(result.scalars().all())

    # 移除当前菜单（如果在列表中）
    siblings = [s for s in siblings if s.id != menu.id]

    # 在新位置插入
    insert_pos = max(0, min(data.new_sort_order, len(siblings)))
    siblings.insert(insert_pos, menu)

    # 重新编号
    for idx, sibling in enumerate(siblings):
        sibling.sort_order = idx

    await db.commit()

    return success(message="菜单已移动")
