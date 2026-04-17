from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
from app.core.database import Base


class RemoteUrl(Base):
    __tablename__ = "remote_url"

    id = Column(Integer, primary_key=True, index=True)
    route_key = Column(String(100), unique=True, index=True, nullable=False, comment="路由标识，如 openai、weather")
    target_url = Column(String(500), nullable=False, comment="第三方目标地址，如 https://api.openai.com")
    description = Column(String(255), default="", comment="描述")
    headers = Column(Text, default=None, comment="附加请求头，JSON 格式")
    timeout = Column(Integer, default=30, comment="超时时间(秒)")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
