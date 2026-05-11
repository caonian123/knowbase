"""
热数据审计日志表 ORM 模型
存储最近7天的审计日志，便于快速查询
"""
from sqlalchemy import Column, BigInteger, String, Integer, DateTime, Text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.sql import func

from app.core.database import Base


class AuditLogHot(Base):
    """热数据审计日志表（最近7天）"""

    __tablename__ = "sys_audit_logs_hot"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="主键ID")
    request_id = Column(String(64), nullable=False, index=True, comment="请求ID")
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True, comment="请求时间戳")
    client_ip = Column(INET, nullable=False, index=True, comment="客户端IP")
    user_id = Column(String(64), nullable=True, index=True, comment="用户ID")
    username = Column(String(100), nullable=True, comment="用户名")
    method = Column(String(10), nullable=False, comment="HTTP方法")
    path = Column(String(500), nullable=False, comment="请求路径")
    query_string = Column(Text, nullable=True, comment="查询字符串")
    status_code = Column(Integer, nullable=False, comment="响应状态码")
    response_time = Column(Integer, nullable=True, comment="响应时间(ms)")
    request_size = Column(Integer, nullable=True, comment="请求大小(字节)")
    response_size = Column(Integer, nullable=True, comment="响应大小(字节)")
    user_agent = Column(Text, nullable=True, comment="User-Agent")
    referer = Column(String(500), nullable=True, comment="Referer")
    headers_hash = Column(String(64), nullable=True, comment="请求头哈希")
    body_hash = Column(String(64), nullable=True, comment="请求体哈希")
    error_message = Column(Text, nullable=True, comment="错误信息")
    auth_type = Column(String(20), nullable=True, comment="认证类型: api_key/jwt/oauth2")
    phase = Column(String(20), nullable=True, comment="处理阶段")
    module = Column(String(20), nullable=True, comment="模块")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
