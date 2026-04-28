from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class APIResponse(BaseModel):
    code: int = 0
    message: str = "success"
    data: Optional[Any] = None
    
    model_config = {
        "arbitrary_types_allowed": True
    }


class UserInfo(BaseModel):
    id: str
    username: str
    email: str
    avatar: Optional[str] = None
    role: str = "user"
    permissions: List[str] = []
    createdAt: Optional[str] = None
    lastLoginAt: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str
    captchaId: str
    captcha: str


class TokenResponse(BaseModel):
    token: str
    refreshToken: str
    expiresIn: int
    user: UserInfo


class RefreshTokenRequest(BaseModel):
    refreshToken: str


class MessageFile(BaseModel):
    id: str
    name: str
    url: str
    type: str
    size: int


class ChatMessage(BaseModel):
    id: str
    role: str
    content: str
    createdAt: str
    files: Optional[List[MessageFile]] = None


class Conversation(BaseModel):
    id: str
    title: str
    createdAt: str
    updatedAt: str
    preview: Optional[str] = None


class ConversationDetail(Conversation):
    messages: List[ChatMessage]


class ConversationListResponse(BaseModel):
    conversations: List[Conversation]
    total: int
    page: int = 1
    limit: int = 20


class ChatRequestFile(BaseModel):
    id: str
    name: str
    type: str


class ChatRequest(BaseModel):
    conversationId: Optional[str] = None
    model: str
    knowledgeBaseIds: Optional[List[str]] = None
    message: str
    files: Optional[List[ChatRequestFile]] = None


class ChatResponse(BaseModel):
    messageId: str
    conversationId: str


class UploadedFileResponse(BaseModel):
    id: str
    name: str
    url: str
    type: str
    size: int
    createdAt: str


class ModelInfo(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None
    maxTokens: Optional[int] = None


class ModelListResponse(BaseModel):
    models: List[ModelInfo]


class KnowledgeBase(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None
    documentCount: Optional[int] = None
    createdAt: str


class KnowledgeBaseListResponse(BaseModel):
    knowledgeBases: List[KnowledgeBase]


class CaptchaResponse(BaseModel):
    captchaId: str
    image: str
