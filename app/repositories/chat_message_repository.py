from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat_message import ChatMessage


class ChatMessageRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_chat_id(self, chat_id: str, user_id: Optional[int] = None) -> List[ChatMessage]:
        stmt = select(ChatMessage).where(ChatMessage.chat_id == chat_id)
        if user_id:
            stmt = stmt.where(ChatMessage.user_id == user_id)
        stmt = stmt.order_by(ChatMessage.create_time.asc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(self, message_id: int) -> Optional[ChatMessage]:
        result = await self.db.execute(
            select(ChatMessage).where(ChatMessage.id == message_id)
        )
        return result.scalar_one_or_none()

    async def create(self, message: ChatMessage) -> ChatMessage:
        self.db.add(message)
        await self.db.flush()
        await self.db.refresh(message)
        return message
