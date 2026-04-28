from sqlalchemy import Column, Integer, String, DateTime, JSON
from sqlalchemy.sql import func
from app.core.database import Base


class Knowledge(Base):
    """知识库表"""
    __tablename__ = "knowledge"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True)
    name = Column(String(200), nullable=False)
    type = Column(Integer, nullable=False, default=0)
    description = Column(String(255), nullable=True)
    model = Column(String(255), nullable=True)
    collection_name = Column(String(255), nullable=True)
    index_name = Column(String(255), nullable=True)
    state = Column(Integer, nullable=True)
    metadata_fields = Column(JSON, nullable=True)
    create_time = Column(DateTime(timezone=True), server_default=func.now())
    update_time = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __str__(self):
        return self.name
