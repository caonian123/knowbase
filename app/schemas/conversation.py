from pydantic import BaseModel, field_validator
from typing import Optional, List, Any
from datetime import datetime
import json


# ==================== 请求模型 ====================

class CreateConversationRequest(BaseModel):
    """创建会话请求"""
    title: Optional[str] = "新对话"


class RenameConversationRequest(BaseModel):
    """重命名会话请求"""
    title: str


# ==================== 响应模型 ====================

class ConversationResponse(BaseModel):
    """会话响应"""
    id: str
    user_id: str
    title: str
    preview: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True, "protected_namespaces": ()}


class MessageResponse(BaseModel):
    """消息响应"""
    id: str
    conversation_id: str
    role: str
    content: Optional[str] = None
    model_name: Optional[str] = None
    knowledge_base_ids: Optional[List[str]] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True, "protected_namespaces": ()}
    
    @field_validator('knowledge_base_ids', mode='before')
    @classmethod
    def validate_knowledge_base_ids(cls, v: Any) -> Optional[List[str]]:
        """处理从数据库中取出的知识 ID 字段"""
        if v is None:
            return None
        if isinstance(v, list):
            return v
        # 如果是字符串，尝试解析为 JSON
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
                return None
            except (json.JSONDecodeError, TypeError):
                return None
        return None


class ConversationDetailResponse(ConversationResponse):
    """会话详情（含消息列表）"""
    messages: List[MessageResponse] = []


class ConversationListResponse(BaseModel):
    """会话列表响应"""
    conversations: List[ConversationResponse]
    total: int
    page: int = 1
    limit: int = 20
