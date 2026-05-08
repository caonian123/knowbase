from sqlalchemy import Column, BigInteger, Integer, String, DateTime, Text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.sql import func
from app.core.database import Base


class AuthLog(Base):
    """认证日志表"""
    __tablename__ = "sys_auth_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(String(64), nullable=True)
    auth_type = Column(String(20), nullable=False, comment="认证类型: api_key/jwt/oauth2")
    ip_address = Column(INET, nullable=True)
    user_agent = Column(Text, nullable=True)
    request_path = Column(String(500), nullable=True)
    status = Column(String(20), nullable=False, comment="success/failure")
    failure_reason = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
