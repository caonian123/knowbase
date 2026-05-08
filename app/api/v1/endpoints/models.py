from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user
from app.models.user import User
from app.schemas.llm_model import ModelListResponse
from app.schemas.knowledge import KnowledgeBaseListResponse
from app.repositories.model_repository import ModelRepository
from app.repositories.knowledge_base_repository import KnowledgeBaseRepository
from app.services.model_service import ModelService
from app.services.knowledge_service import KnowledgeService

router = APIRouter()


@router.get("/models", response_model=ModelListResponse)
async def get_models(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取可用模型列表"""
    model_repo = ModelRepository(db)
    model_service = ModelService(model_repo)
    models = await model_service.get_models()
    return ModelListResponse(models=models)


@router.get("/models/knowledge-bases", response_model=KnowledgeBaseListResponse)
async def get_knowledge_bases(
    search: str = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取知识库列表"""
    knowledge_repo = KnowledgeBaseRepository(db)
    knowledge_service = KnowledgeService(knowledge_repo)
    knowledge_bases = await knowledge_service.get_all_knowledge_bases(search=search)
    return KnowledgeBaseListResponse(knowledge_bases=knowledge_bases)
