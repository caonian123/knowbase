from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message_feedback import MessageFeedback


class MessageFeedbackRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, feedback_id: str) -> Optional[MessageFeedback]:
        result = await self.db.execute(
            select(MessageFeedback).where(MessageFeedback.id == feedback_id)
        )
        return result.scalar_one_or_none()

    async def get_by_message_and_user(self, message_id: str, user_id: str) -> Optional[MessageFeedback]:
        result = await self.db.execute(
            select(MessageFeedback).where(
                MessageFeedback.message_id == message_id,
                MessageFeedback.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_message_ids(self, message_ids: List[str], user_id: str) -> List[MessageFeedback]:
        result = await self.db.execute(
            select(MessageFeedback).where(
                MessageFeedback.message_id.in_(message_ids),
                MessageFeedback.user_id == user_id,
            )
        )
        return list(result.scalars().all())

    async def create(self, feedback: MessageFeedback) -> MessageFeedback:
        self.db.add(feedback)
        await self.db.flush()
        await self.db.refresh(feedback)
        return feedback

    async def update(self, feedback: MessageFeedback) -> MessageFeedback:
        await self.db.flush()
        await self.db.refresh(feedback)
        return feedback
