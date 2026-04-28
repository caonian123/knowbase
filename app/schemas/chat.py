from pydantic import BaseModel, Field
from typing import Optional, List


# ==================== 请求模型 ====================

class ChatRequestFile(BaseModel):
    """聊天请求中的文件引用"""
    id: str
    name: str
    type: str


class ChatRequest(BaseModel):
    """发送消息请求"""
    conversation_id: Optional[str] = Field(None, alias="conversationId")
    model: str
    knowledge_base_ids: Optional[List[str]] = Field(None, alias="knowledgeBaseIds")
    message: str
    files: Optional[List[ChatRequestFile]] = None

    model_config = {"populate_by_name": True}


class StopChatRequest(BaseModel):
    """停止生成请求"""
    conversation_id: str = Field(alias="conversationId")

    model_config = {"populate_by_name": True}


class FeedbackRequest(BaseModel):
    """消息反馈请求"""
    message_id: str = Field(alias="messageId")
    is_like: Optional[bool] = Field(None, alias="isLike")
    feedback_text: Optional[str] = Field(None, alias="feedbackText")

    model_config = {"populate_by_name": True}


class GetFeedbacksRequest(BaseModel):
    """获取多条消息反馈请求"""
    message_ids: List[str] = Field(alias="messageIds")

    model_config = {"populate_by_name": True}


# ==================== 响应模型 ====================

class ChatResponse(BaseModel):
    """发送消息响应"""
    message_id: str = Field(alias="messageId")
    conversation_id: str = Field(alias="conversationId")
    content: str

    model_config = {"populate_by_name": True}


class FeedbackResponse(BaseModel):
    """消息反馈响应"""
    success: bool
    feedback: Optional[dict] = None


class FeedbacksResponse(BaseModel):
    """多条消息反馈响应"""
    feedbacks: dict
