from typing import Optional, List, Tuple
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message_session import MessageSession


class MessageSessionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_chat_id(self, chat_id: str, user_id: int) -> Optional[MessageSession]:
        result = await self.db.execute(
            select(MessageSession).where(
                MessageSession.chat_id == chat_id,
                MessageSession.user_id == user_id,
                MessageSession.is_delete == False,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_user_id(
        self, user_id: int, search: Optional[str] = None,
        skip: int = 0, limit: int = 20,
    ) -> Tuple[List[MessageSession], int]:
        """获取用户的会话列表，返回 (列表, 总数)"""
        base_where = [
            MessageSession.user_id == user_id,
            MessageSession.is_delete == False,
        ]
        if search:
            base_where.append(
                or_(
                    MessageSession.flow_name.ilike(f"%{search}%"),
                    MessageSession.flow_description.ilike(f"%{search}%"),
                )
            )

        # 总数
        count_stmt = select(func.count()).select_from(MessageSession).where(*base_where)
        total_result = await self.db.execute(count_stmt)
        total = total_result.scalar() or 0

        # 列表
        stmt = (
            select(MessageSession)
            .where(*base_where)
            .order_by(MessageSession.update_time.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all()), total

    async def create(self, session: MessageSession) -> MessageSession:
        self.db.add(session)
        await self.db.flush()
        await self.db.refresh(session)
        return session

    async def update(self, session: MessageSession) -> MessageSession:
        await self.db.flush()
        await self.db.refresh(session)
        return session

    async def soft_delete(self, chat_id: str, user_id: int) -> bool:
        session = await self.get_by_chat_id(chat_id, user_id)
        if not session:
            return False
        session.is_delete = True
        await self.db.flush()
        return True
