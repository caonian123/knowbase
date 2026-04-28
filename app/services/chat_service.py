import uuid
import json
import random
import logging
import traceback
from typing import Optional, List, AsyncGenerator

from fastapi import HTTPException, status

from app.models.conversation import Conversation
from app.models.message import Message
from app.models.message_feedback import MessageFeedback
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.message_feedback_repository import MessageFeedbackRepository
from app.schemas.chat import ChatRequest

logger = logging.getLogger(__name__)


# 内存中的停止请求标记（单进程有效，多 worker 需改用 Redis）
STOP_REQUESTS: set = set()

# 流式请求最大重试次数
MAX_STREAM_RETRIES = 2


def generate_response_text(user_message: str) -> str:
    """生成模拟回复（占位实现，后续对接真实 LLM）"""
    responses = [
        f"好的，我理解您的问题是：'{user_message}'。让我为您详细解答...\n\n首先，我们需要明确问题的核心。根据您提到的内容，我认为可以从以下几个方面分析：\n\n1. **背景理解**：这个问题涉及到多个层面的知识。\n2. **解决方案**：我为您准备了几种可行的方案。\n3. **实施建议**：如果您决定实施，我建议按步骤进行。\n\n希望我的回答对您有帮助！如有其他问题，请随时问我。",
        f"感谢您的提问！关于'{user_message}'，我有以下见解：\n\n这是一个很好的问题。让我从多个角度来分析：\n\n- 技术角度：从技术实现来看...\n- 业务角度：从业务逻辑来看...\n- 用户体验角度：从用户角度来看...\n\n如果您有更具体的场景，我可以给出更针对性的建议！",
        f"收到您的消息：'{user_message}'\n\n我来为您提供一些有用的信息和建议。\n\n**核心要点**：\n- 要点一：...\n- 要点二：...\n- 要点三：...\n\n**下一步行动**：\n如果您需要进一步的讨论，我很乐意继续深入探讨！",
    ]
    return random.choice(responses)


class ChatService:
    def __init__(
        self,
        conversation_repo: ConversationRepository,
        message_repo: MessageRepository,
        feedback_repo: Optional[MessageFeedbackRepository] = None,
    ):
        self.conversation_repo = conversation_repo
        self.message_repo = message_repo
        self.feedback_repo = feedback_repo

    async def _ensure_conversation(
        self, user_id: str, request: ChatRequest,
    ) -> str:
        """确保会话存在，不存在则创建，返回 conversation_id"""
        conv_id = request.conversation_id
        if conv_id:
            conversation = await self.conversation_repo.get_by_id(conv_id, user_id)
            if not conversation:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="会话不存在",
                )
            return conv_id

        # 创建新会话
        title = request.message[:30] if len(request.message) > 30 else request.message
        conversation = Conversation(
            id=uuid.uuid4().hex[:16],
            user_id=user_id,
            title=title,
            preview=request.message[:100],
            is_deleted=False,
        )
        await self.conversation_repo.create(conversation)
        return conversation.id

    async def chat(self, user_id: str, request: ChatRequest) -> dict:
        """普通聊天响应"""
        conversation_id = await self._ensure_conversation(user_id, request)
        response_text = generate_response_text(request.message)

        # 保存用户消息
        user_msg = Message(
            id=uuid.uuid4().hex[:16],
            conversation_id=conversation_id,
            role="user",
            content=request.message,
            model_name=request.model,
            knowledge_base_ids=request.knowledge_base_ids,
            is_deleted=False,
        )
        await self.message_repo.create(user_msg)

        # 保存助手消息
        assistant_msg = Message(
            id=uuid.uuid4().hex[:16],
            conversation_id=conversation_id,
            role="assistant",
            content=response_text,
            model_name=request.model,
            is_deleted=False,
        )
        await self.message_repo.create(assistant_msg)

        # 更新会话 preview
        conversation = await self.conversation_repo.get_by_id(conversation_id, user_id)
        if conversation:
            conversation.preview = response_text[:100]
            await self.conversation_repo.update(conversation)

        return {
            "message_id": assistant_msg.id,
            "conversation_id": conversation_id,
            "content": response_text,
        }

    async def prepare_stream(self, user_id: str, request: ChatRequest) -> dict:
        """流式聊天前置准备：完成所有数据库操作，返回流式所需数据

        必须在 StreamingResponse 创建之前调用，避免异步生成器执行时
        数据库会话已被 FastAPI 依赖清理而关闭的问题。
        """
        try:
            conversation_id = await self._ensure_conversation(user_id, request)
            response_text = generate_response_text(request.message)

            # 保存用户消息
            user_msg = Message(
                id=uuid.uuid4().hex[:16],
                conversation_id=conversation_id,
                role="user",
                content=request.message,
                model_name=request.model,
                knowledge_base_ids=request.knowledge_base_ids,
                is_deleted=False,
            )
            await self.message_repo.create(user_msg)

            # 保存助手消息
            assistant_msg = Message(
                id=uuid.uuid4().hex[:16],
                conversation_id=conversation_id,
                role="assistant",
                content=response_text,
                model_name=request.model,
                is_deleted=False,
            )
            await self.message_repo.create(assistant_msg)

            # 更新会话 preview
            conversation = await self.conversation_repo.get_by_id(conversation_id, user_id)
            if conversation:
                conversation.preview = response_text[:100]
                await self.conversation_repo.update(conversation)

            logger.info(f"Stream prepared: conv={conversation_id}, msg={assistant_msg.id}")
            return {
                "conversation_id": conversation_id,
                "message_id": assistant_msg.id,
                "response_text": response_text,
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"prepare_stream failed: {traceback.format_exc()}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"流式响应准备失败: {str(e)}",
            )

    @staticmethod
    async def sse_generator(data: dict) -> AsyncGenerator[str, None]:
        """纯 SSE 数据生成器，不访问数据库，可安全在 StreamingResponse 中使用

        包含异常兜底：即使生成过程出错，也会发送 error 类型的 SSE 事件，
        确保客户端能收到错误通知而非无限等待。
        """
        try:
            yield f"data: {json.dumps({'type': 'content', 'content': data['response_text']})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'messageId': data['message_id'], 'conversationId': data['conversation_id']})}\n\n"
        except Exception as e:
            logger.error(f"SSE generation error: {traceback.format_exc()}")
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"

    def stop_chat(self, conversation_id: str) -> None:
        """标记停止生成"""
        STOP_REQUESTS.add(conversation_id)

    async def message_feedback(
        self, user_id: str, message_id: str,
        is_like: Optional[bool] = None,
        feedback_text: Optional[str] = None,
    ) -> dict:
        """消息反馈（顶/踩/取消）"""
        if not self.feedback_repo:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="反馈服务未初始化",
            )

        message = await self.message_repo.get_by_id(message_id)
        if not message:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="消息不存在",
            )

        # 查找已有反馈
        existing = await self.feedback_repo.get_by_message_and_user(message_id, user_id)

        if existing:
            if is_like is None:
                # 取消反馈 - 删除记录
                existing.is_like = None
                existing.feedback_text = None
            else:
                existing.is_like = is_like
                existing.feedback_text = feedback_text
            await self.feedback_repo.update(existing)
            return {"success": True, "feedback": {"message_id": message_id, "is_like": existing.is_like}}
        else:
            if is_like is not None:
                feedback = MessageFeedback(
                    id=uuid.uuid4().hex[:16],
                    message_id=message_id,
                    user_id=user_id,
                    is_like=is_like,
                    feedback_text=feedback_text,
                )
                await self.feedback_repo.create(feedback)
                return {"success": True, "feedback": {"message_id": message_id, "is_like": is_like}}
            return {"success": True, "feedback": {"message_id": message_id, "is_like": None}}

    async def get_feedbacks(self, user_id: str, message_ids: List[str]) -> dict:
        """获取多条消息的反馈状态"""
        if not self.feedback_repo:
            return {}

        feedbacks = {}
        feedback_list = await self.feedback_repo.get_by_message_ids(message_ids, user_id)
        for fb in feedback_list:
            feedbacks[fb.message_id] = {
                "is_like": fb.is_like,
                "feedback_text": fb.feedback_text,
            }

        # 没有反馈的消息也返回默认值
        for msg_id in message_ids:
            if msg_id not in feedbacks:
                feedbacks[msg_id] = {"is_like": None, "feedback_text": None}

        return feedbacks
