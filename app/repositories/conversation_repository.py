import uuid
from typing import Optional, List, Tuple
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation


class ConversationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, conversation_id: str, user_id: str) -> Optional[Conversation]:
        result = await self.db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.is_deleted == False,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_user_id(
        self, user_id: str, search: Optional[str] = None,
        skip: int = 0, limit: int = 20,
    ) -> Tuple[List[Conversation], int]:
        """获取用户的会话列表，返回 (列表, 总数)"""
        base_where = [
            Conversation.user_id == user_id,
            Conversation.is_deleted == False,
        ]
        if search:
            base_where.append(
                or_(
                    Conversation.title.ilike(f"%{search}%"),
                    Conversation.preview.ilike(f"%{search}%"),
                )
            )

        count_stmt = select(func.count()).select_from(Conversation).where(*base_where)
        total_result = await self.db.execute(count_stmt)
        total = total_result.scalar() or 0

        stmt = (
            select(Conversation)
            .where(*base_where)
            .order_by(Conversation.updated_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        conversations = result.scalars().all()
        return list(conversations), total

    async def create(self, conversation: Conversation) -> Conversation:
        self.db.add(conversation)
        await self.db.flush()
        await self.db.refresh(conversation)
        return conversation

    async def update(self, conversation: Conversation) -> Conversation:
        await self.db.flush()
        await self.db.refresh(conversation)
        return conversation

    async def soft_delete(self, conversation_id: str, user_id: str) -> bool:
        conversation = await self.get_by_id(conversation_id, user_id)
        if not conversation:
            return False
        conversation.is_deleted = True
        await self.db.flush()
        return True
