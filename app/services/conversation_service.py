import uuid
from typing import Optional, List, Tuple

from fastapi import HTTPException, status

from app.models.conversation import Conversation
from app.models.message import Message
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository


class ConversationService:
    def __init__(
        self,
        conversation_repo: ConversationRepository,
        message_repo: MessageRepository,
    ):
        self.conversation_repo = conversation_repo
        self.message_repo = message_repo

    async def list_conversations(
        self, user_id: str, search: Optional[str] = None,
        page: int = 1, limit: int = 20,
    ) -> Tuple[List[Conversation], int]:
        skip = (page - 1) * limit
        return await self.conversation_repo.get_by_user_id(user_id, search, skip, limit)

    async def get_conversation(self, conversation_id: str, user_id: str) -> Conversation:
        conversation = await self.conversation_repo.get_by_id(conversation_id, user_id)
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="会话不存在",
            )
        return conversation

    async def get_conversation_messages(
        self, conversation_id: str, user_id: str,
    ) -> List[Message]:
        return await self.message_repo.get_by_conversation_id(conversation_id)

    async def create_conversation(
        self, user_id: str, title: Optional[str] = "新对话",
    ) -> Conversation:
        conversation = Conversation(
            id=uuid.uuid4().hex[:16],
            user_id=user_id,
            title=title or "新对话",
            is_deleted=False,
        )
        return await self.conversation_repo.create(conversation)

    async def rename_conversation(
        self, conversation_id: str, user_id: str, title: str,
    ) -> Conversation:
        conversation = await self.conversation_repo.get_by_id(conversation_id, user_id)
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="会话不存在",
            )
        conversation.title = title
        return await self.conversation_repo.update(conversation)

    async def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        deleted = await self.conversation_repo.soft_delete(conversation_id, user_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="会话不存在",
            )
        return True
