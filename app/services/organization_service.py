from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.organization import Organization


class OrganizationService:
    """组织机构服务"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, org_id: int) -> Optional[Organization]:
        result = await self.db.execute(
            select(Organization).where(Organization.id == org_id)
        )
        return result.scalar_one_or_none()

    async def get_by_code(self, code: str) -> Optional[Organization]:
        result = await self.db.execute(
            select(Organization).where(Organization.code == code)
        )
        return result.scalar_one_or_none()

    async def list_all(self, is_active: Optional[bool] = None) -> List[Organization]:
        query = select(Organization).order_by(Organization.sort_order, Organization.id)
        if is_active is not None:
            query = query.where(Organization.is_active == is_active)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_tree(self) -> List[dict]:
        orgs = await self.list_all()
        org_map = {}
        for org in orgs:
            org_map[org.id] = {
                "id": org.id,
                "name": org.name,
                "code": org.code,
                "parent_id": org.parent_id,
                "path": org.path,
                "level": org.level,
                "description": org.description,
                "leader": org.leader,
                "sort_order": org.sort_order,
                "is_active": org.is_active,
                "created_at": org.created_at.isoformat() if org.created_at else None,
                "updated_at": org.updated_at.isoformat() if org.updated_at else None,
                "children": [],
            }

        tree = []
        for org_id, org_data in org_map.items():
            parent_id = org_data["parent_id"]
            if parent_id and parent_id in org_map:
                org_map[parent_id]["children"].append(org_data)
            else:
                tree.append(org_data)

        return tree

    async def create(self, name: str, code: str, parent_id: Optional[int] = None,
                     description: Optional[str] = None, leader: Optional[str] = None,
                     sort_order: int = 0) -> Organization:
        org = Organization(
            name=name,
            code=code,
            parent_id=parent_id,
            description=description,
            leader=leader,
            sort_order=sort_order,
        )
        self.db.add(org)
        await self.db.flush()
        await self.db.refresh(org)
        return org

    async def update(self, org_id: int, **kwargs) -> Optional[Organization]:
        org = await self.get_by_id(org_id)
        if not org:
            return None
        # 允许显式设置为 None 的字段，以及允许 falsy 值（如 is_active=False, sort_order=0）
        nullable_or_falsy_fields = ('is_active', 'parent_id', 'description', 'leader', 'sort_order', 'code')
        for key, value in kwargs.items():
            if hasattr(org, key):
                if value is not None or key in nullable_or_falsy_fields:
                    setattr(org, key, value)
        # 更新物化路径和层级
        if 'parent_id' in kwargs:
            await self._update_path_and_level(org)
        await self.db.flush()
        await self.db.refresh(org)
        return org

    async def _update_path_and_level(self, org: Organization):
        """更新组织的物化路径和层级深度"""
        if org.parent_id is None:
            org.path = str(org.id)
            org.level = 1
        else:
            parent = await self.get_by_id(org.parent_id)
            if parent:
                org.path = f"{parent.path}.{org.id}" if parent.path else str(org.id)
                org.level = (parent.level or 0) + 1
            else:
                org.path = str(org.id)
                org.level = 1

    async def delete(self, org_id: int) -> bool:
        org = await self.get_by_id(org_id)
        if not org:
            return False
        result = await self.db.execute(
            select(Organization).where(Organization.parent_id == org_id)
        )
        children = result.scalars().all()
        if children:
            return False
        await self.db.delete(org)
        await self.db.flush()
        return True

    async def get_descendant_ids(self, org_id: int) -> List[int]:
        all_orgs = await self.list_all()
        org_map = {org.id: org.parent_id for org in all_orgs}

        descendants = []
        queue = [org_id]
        while queue:
            current = queue.pop(0)
            for oid, pid in org_map.items():
                if pid == current and oid not in descendants:
                    descendants.append(oid)
                    queue.append(oid)
        return descendants
