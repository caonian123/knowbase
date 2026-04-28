from sqlalchemy import Column, Integer, String, DateTime, Boolean, JSON, Text
from sqlalchemy.sql import func
from app.core.database import Base


class ChatMessage(Base):
    """聊天消息表"""
    __tablename__ = "chatmessage"

    id = Column(Integer, primary_key=True, index=True)
    is_bot = Column(Boolean, nullable=False, default=False)
    source = Column(Integer, nullable=True)
    mark_status = Column(Integer, nullable=True)
    mark_user = Column(Integer, nullable=True)
    mark_user_name = Column(String(255), nullable=True)
    message = Column(Text, nullable=True)
    extra = Column(Text, nullable=True)
    type = Column(String(255), nullable=False, default="")
    category = Column(String(32), nullable=False, default="")
    flow_id = Column(String(255), nullable=False, default="")
    chat_id = Column(String(255), nullable=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    liked = Column(Integer, nullable=True, default=0)
    solved = Column(Integer, nullable=True, default=0)
    copied = Column(Integer, nullable=True, default=0)
    sensitive_status = Column(Integer, nullable=True, default=0)
    sender = Column(String(255), nullable=True)
    intermediate_steps = Column(Text, nullable=True)
    files = Column(String(4096), nullable=True)
    remark = Column(String(4096), nullable=True)
    create_time = Column(DateTime(timezone=True), server_default=func.now())
    update_time = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    receiver = Column(JSON, nullable=True)

    def __str__(self):
        return f"ChatMessage({self.id}, {self.category})"
