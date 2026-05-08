import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user
from app.models.user import User
from app.schemas.conversation import (
    CreateConversationRequest,
    RenameConversationRequest,
    ConversationResponse,
    ConversationDetailResponse,
    ConversationListResponse,
    MessageResponse,
)
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.conversation_service import ConversationService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/conversation", response_model=ConversationListResponse)
async def get_conversations(
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取会话列表"""
    conversation_repo = ConversationRepository(db)
    message_repo = MessageRepository(db)
    service = ConversationService(conversation_repo, message_repo)

    conversations, total = await service.list_conversations(
        user_id=current_user.id, search=search, page=page, limit=limit,
    )
    conversation_responses = [ConversationResponse.model_validate(c) for c in conversations]
    return ConversationListResponse(
        conversations=conversation_responses,
        total=total,
        page=page,
        limit=limit,
    )


@router.post("/conversation", response_model=ConversationResponse, status_code=201)
async def create_conversation(
    request: CreateConversationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建新会话"""
    conversation_repo = ConversationRepository(db)
    message_repo = MessageRepository(db)
    service = ConversationService(conversation_repo, message_repo)

    conversation = await service.create_conversation(
        user_id=current_user.id,
        title=request.title,
    )
    return ConversationResponse.model_validate(conversation)


@router.get("/conversation/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取会话详情（含消息列表）"""
    try:
        conversation_repo: ConversationRepository = ConversationRepository(db)
        message_repo = MessageRepository(db)
        service = ConversationService(conversation_repo, message_repo)

        conversation = await service.get_conversation(conversation_id, current_user.id)
        messages = await service.get_conversation_messages(conversation_id, current_user.id)

        # 构建 MessageResponse
        # knowledge_base_ids 已在 repository 层通过 _parse_pg_array 解析为列表
        message_responses = []
        for m in messages:
            kb_ids = m.knowledge_base_ids
            # 兼容性处理：若 repository 未解析（如旧路径），则在此解析
            if isinstance(kb_ids, str):
                try:
                    import json
                    kb_ids = json.loads(kb_ids)
                    if not isinstance(kb_ids, list):
                        kb_ids = None
                except Exception:
                    kb_ids = None

            message_responses.append(MessageResponse(
                id=m.id,
                conversation_id=m.conversation_id,
                role=m.role,
                content=m.content,
                model_name=m.model_name,
                knowledge_base_ids=kb_ids,
                created_at=m.created_at
            ))

        return ConversationDetailResponse(
            id=conversation.id,
            user_id=conversation.user_id,
            title=conversation.title,
            preview=conversation.preview,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
            messages=message_responses,
        )
    except HTTPException:
        # 重新抛出 HTTP 异常
        raise
    except Exception as e:
        # 记录详细错误信息
        logger.exception(f"获取会话详情出错: {str(e)}")
        # 返回友好的错误信息
        raise HTTPException(status_code=500, detail="获取会话详情失败，请稍后重试")


@router.put("/conversation/{conversation_id}", response_model=ConversationResponse)
async def rename_conversation(
    conversation_id: str,
    request: RenameConversationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """重命名会话"""
    conversation_repo = ConversationRepository(db)
    message_repo = MessageRepository(db)
    service = ConversationService(conversation_repo, message_repo)

    conversation = await service.rename_conversation(
        conversation_id=conversation_id,
        user_id=current_user.id,
        title=request.title,
    )
    return ConversationResponse.model_validate(conversation)


@router.delete("/conversation/{conversation_id}", status_code=200)
async def delete_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除会话（软删除）"""
    conversation_repo = ConversationRepository(db)
    message_repo = MessageRepository(db)
    service = ConversationService(conversation_repo, message_repo)

    await service.delete_conversation(conversation_id, current_user.id)
