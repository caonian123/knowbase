from sqlalchemy import Column, String, DateTime, Boolean, Text
from sqlalchemy.sql import func
from app.core.database import Base


class MessageFeedback(Base):
    """消息反馈表"""
    __tablename__ = "message_feedbacks"

    id = Column(String(64), primary_key=True)
    message_id = Column(String(64), nullable=False, index=True)
    user_id = Column(String(64), nullable=False, index=True)
    is_like = Column(Boolean, nullable=True)
    feedback_text = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, nullable=False, default=False)

    def __str__(self):
        return f"MessageFeedback({self.id})"
