from sqlalchemy import Column, BigInteger, Integer, String, Boolean, DateTime, Text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.sql import func
from app.core.database import Base


class RoutingLog(Base):
    """路由日志表"""
    __tablename__ = "sys_routing_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    request_id = Column(String(64), nullable=False, comment="请求ID")
    service_name = Column(String(100), nullable=False, comment="服务名称")
    route_id = Column(String(50), nullable=True, comment="路由ID")
    node_id = Column(String(50), nullable=True, comment="节点ID")
    client_ip = Column(INET, nullable=True, comment="客户端IP")
    request_path = Column(String(500), nullable=False, comment="请求路径")
    request_method = Column(String(10), nullable=False, comment="请求方法")
    response_status = Column(Integer, nullable=True, comment="响应状态码")
    response_time = Column(Integer, nullable=True, comment="响应时间(ms)")
    is_success = Column(Boolean, nullable=True, comment="是否成功")
    error_message = Column(Text, nullable=True, comment="错误信息")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
