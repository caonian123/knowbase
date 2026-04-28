from typing import Optional, List

from app.models.knowledge_base import KnowledgeBase
from app.repositories.knowledge_base_repository import KnowledgeBaseRepository


class KnowledgeService:
    def __init__(self, knowledge_repo: KnowledgeBaseRepository):
        self.knowledge_repo = knowledge_repo

    async def get_knowledge(self, knowledge_id: str) -> KnowledgeBase:
        knowledge = await self.knowledge_repo.get_by_id(knowledge_id)
        if not knowledge:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Knowledge base not found")
        return knowledge

    async def get_all_knowledge_bases(
        self, search: Optional[str] = None, skip: int = 0, limit: int = 100
    ) -> List[KnowledgeBase]:
        if search:
            return await self.knowledge_repo.search(search, skip, limit)
        return await self.knowledge_repo.get_all(skip, limit)

    async def get_user_knowledge_bases(
        self, user_id: str, skip: int = 0, limit: int = 100
    ) -> List[KnowledgeBase]:
        return await self.knowledge_repo.get_by_created_by(user_id, skip, limit)
