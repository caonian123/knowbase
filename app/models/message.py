from sqlalchemy import Column, String, DateTime, Boolean, Text
from sqlalchemy.sql import func
from app.core.database import Base


class Message(Base):
    """消息表"""
    __tablename__ = "messages"

    id = Column(String(64), primary_key=True)
    conversation_id = Column(String(64), nullable=False, index=True)
    role = Column(String(20), nullable=False)  # user / assistant / system
    content = Column(Text, nullable=False)  # 数据库定义为 NOT NULL
    model_name = Column(String(100), nullable=True)
    # 数据库实际类型为 varchar(64)[]（PostgreSQL 数组），但此处映射为 Text。
    # 原因：KingBase 兼容性补丁禁用了 asyncpg 的 set_type_codec 和
    # _introspect_types，导致 asyncpg 无法编解码 varchar[] 类型参数。
    # - SELECT：使用 cast(... AS text) 绕过解码问题，再通过 _parse_pg_array 解析
    # - INSERT：在 repository 中使用原生 SQL 直接嵌入数组字面量，绕过类型自省
    knowledge_base_ids = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_deleted = Column(Boolean, nullable=False, default=False)

    def __str__(self):
        return f"Message({self.id}, {self.role})"
