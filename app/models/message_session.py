from sqlalchemy import Column, Integer, String, DateTime, Boolean, JSON, Text
from sqlalchemy.sql import func
from app.core.database import Base


class MessageSession(Base):
    """会话/对话表"""
    __tablename__ = "message_session"

    chat_id = Column(String(255), primary_key=True)
    flow_id = Column(String(255), nullable=False, default="")
    flow_type = Column(Integer, nullable=False, default=0)
    flow_name = Column(String(255), nullable=False, default="")
    flow_description = Column(String(255), nullable=True)
    flow_logo = Column(String(255), nullable=True)
    user_id = Column(Integer, nullable=False)
    group_ids = Column(JSON, nullable=True)
    is_delete = Column(Boolean, nullable=True, default=False)
    like = Column(Integer, nullable=True, default=0)
    dislike = Column(Integer, nullable=True, default=0)
    copied = Column(Integer, nullable=True, default=0)
    sensitive_status = Column(Integer, nullable=False, default=1)
    create_time = Column(DateTime(timezone=True), server_default=func.now())
    update_time = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __str__(self):
        return self.chat_id
