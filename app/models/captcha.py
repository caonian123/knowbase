from sqlalchemy import Column, String, DateTime, Boolean, Text
from sqlalchemy.sql import func
from app.core.database import Base


class Captcha(Base):
    """验证码表"""
    __tablename__ = "captchas"

    id = Column(String(64), primary_key=True)
    code = Column(String(10), nullable=False)
    image_data = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_used = Column(Boolean, nullable=False, default=False)

    def __str__(self):
        return self.id
