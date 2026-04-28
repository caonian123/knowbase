from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, JSON
from sqlalchemy.sql import func
from app.core.database import Base


class LlmModel(Base):
    """LLM 模型配置表"""
    __tablename__ = "llm_model"

    id = Column(Integer, primary_key=True, index=True)
    server_id = Column(Integer, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    model_name = Column(String(255), nullable=False)
    model_type = Column(String(20), nullable=True)
    config = Column(JSON, nullable=True)
    status = Column(Integer, nullable=False, default=0)
    remark = Column(Text, nullable=True)
    online = Column(Boolean, nullable=False, default=True)
    user_id = Column(Integer, nullable=False)
    create_time = Column(DateTime(timezone=True), server_default=func.now())
    update_time = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __str__(self):
        return self.name
