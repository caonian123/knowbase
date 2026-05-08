from fastapi import APIRouter, Depends, HTTPException, status as http_status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user
from app.models.user import User
from app.schemas.chat import (
    ChatRequest, ChatResponse, StopChatRequest,
    FeedbackRequest, GetFeedbacksRequest,
    FeedbackResponse, FeedbacksResponse,
)
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.message_feedback_repository import MessageFeedbackRepository
from app.services.chat_service import ChatService

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """发送消息（普通响应）"""
    conversation_repo = ConversationRepository(db)
    message_repo = MessageRepository(db)
    feedback_repo = MessageFeedbackRepository(db)
    service = ChatService(conversation_repo, message_repo, feedback_repo)

    result = await service.chat(current_user.id, request)
    return ChatResponse(**result)


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """发送消息（流式 SSE 响应）

    关键：必须在 StreamingResponse 创建前完成所有数据库操作。
    因为 FastAPI 的依赖注入会在 endpoint return 后立即清理 DB 会话，
    而 StreamingResponse 的异步生成器在此之后才被消费，
    如果生成器中存在 DB 访问，会因为会话已关闭而抛出 500 错误。
    """
    # 请求参数校验
    if not request.message or not request.message.strip():
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="消息内容不能为空",
        )
    if not request.model:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="必须指定模型",
        )

    logger.info(f"Stream chat request: user={current_user.id}, conv={request.conversation_id}, model={request.model}, msg_len={len(request.message)}")

    conversation_repo = ConversationRepository(db)
    message_repo = MessageRepository(db)
    feedback_repo = MessageFeedbackRepository(db)
    service = ChatService(conversation_repo, message_repo, feedback_repo)

    # 先完成所有数据库操作（此时 session 仍然有效）
    stream_data = await service.prepare_stream(current_user.id, request)

    # 创建纯 SSE 生成器（不访问数据库，session 关闭后也可安全执行）
    return StreamingResponse(
        service.sse_generator(stream_data),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 防止 Nginx 缓冲 SSE
        },
    )


@router.post("/chat/stop")
async def stop_chat(
    request: StopChatRequest,
    current_user: User = Depends(get_current_active_user),
):
    """停止生成"""
    from app.services.chat_service import STOP_REQUESTS
    STOP_REQUESTS.add(request.conversation_id)
    return {"stopped": True}


@router.post("/chat/messages/feedback", response_model=FeedbackResponse)
async def message_feedback(
    request: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """消息反馈（顶/踩/取消）"""
    conversation_repo = ConversationRepository(db)
    message_repo = MessageRepository(db)
    feedback_repo = MessageFeedbackRepository(db)
    service = ChatService(conversation_repo, message_repo, feedback_repo)

    result = await service.message_feedback(
        current_user.id, request.message_id, request.is_like, request.feedback_text,
    )
    return FeedbackResponse(**result)


@router.post("/chat/messages/feedbacks", response_model=FeedbacksResponse)
async def get_feedbacks(
    request: GetFeedbacksRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取用户对多条消息的反馈"""
    conversation_repo = ConversationRepository(db)
    message_repo = MessageRepository(db)
    feedback_repo = MessageFeedbackRepository(db)
    service = ChatService(conversation_repo, message_repo, feedback_repo)

    feedbacks = await service.get_feedbacks(current_user.id, request.message_ids)
    return FeedbacksResponse(feedbacks=feedbacks)
