import logging
import uuid
import json
from typing import Optional, List
from sqlalchemy import select, cast, text, Text as SAText
from sqlalchemy.ext.asyncio import AsyncSession
from types import SimpleNamespace

from app.models.message import Message

logger = logging.getLogger(__name__)


class MessageRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _parse_pg_array(value) -> Optional[List[str]]:
        """解析 PostgreSQL 数组的文本格式 {val1,val2} 为 Python 列表

        KingBase/PostgreSQL 中 varchar[] 列经 CAST(... AS text) 后
        返回 {val1,val2} 格式的字符串，需手动解析为列表。
        """
        if value is None:
            return None
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            value = value.strip()
            if not value or value == '{}':
                return None
            # PostgreSQL 数组文本格式: {val1,val2}
            if value.startswith('{') and value.endswith('}'):
                inner = value[1:-1]
                if not inner:
                    return None
                return [item.strip('"') for item in inner.split(',') if item.strip('"')]
            # 尝试 JSON 解析作为后备
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                pass
        return None

    async def get_by_conversation_id(self, conversation_id: str) -> List:
        """获取指定会话的所有消息，按创建时间升序排列

        注意：由于 KingBase 兼容性补丁禁用了 asyncpg 的类型编解码器，
        varchar[] 类型的 knowledge_base_ids 列无法被 asyncpg 正确解码。
        此处使用 cast(knowledge_base_ids, Text) 将数组转换为文本，
        再通过 _parse_pg_array 解析为 Python 列表。
        """
        try:
            # 使用显式列选择 + cast 避免 asyncpg 无法解码 varchar[] 的问题
            stmt = (
                select(
                    Message.id,
                    Message.conversation_id,
                    Message.role,
                    Message.content,
                    Message.model_name,
                    cast(Message.knowledge_base_ids, SAText).label('knowledge_base_ids'),
                    Message.created_at,
                    Message.is_deleted,
                )
                .where(Message.conversation_id == conversation_id, Message.is_deleted == False)
                .order_by(Message.created_at.asc())
            )
            result = await self.db.execute(stmt)
            rows = result.fetchall()

            # 将 Row 转换为 SimpleNamespace 对象，同时解析 knowledge_base_ids
            messages = []
            for row in rows:
                kb_ids = self._parse_pg_array(row.knowledge_base_ids)
                messages.append(SimpleNamespace(
                    id=row.id,
                    conversation_id=row.conversation_id,
                    role=row.role,
                    content=row.content,
                    model_name=row.model_name,
                    knowledge_base_ids=kb_ids,
                    created_at=row.created_at,
                    is_deleted=row.is_deleted,
                ))

            return messages
        except Exception as e:
            logger.error(f"查询会话消息失败: {str(e)}", exc_info=True)
            raise

    async def get_by_id(self, message_id: str) -> Optional[object]:
        """获取单条消息

        同样使用 cast 处理 varchar[] 类型，避免 asyncpg 解码失败。
        """
        try:
            stmt = (
                select(
                    Message.id,
                    Message.conversation_id,
                    Message.role,
                    Message.content,
                    Message.model_name,
                    cast(Message.knowledge_base_ids, SAText).label('knowledge_base_ids'),
                    Message.created_at,
                    Message.is_deleted,
                )
                .where(Message.id == message_id, Message.is_deleted == False)
            )
            result = await self.db.execute(stmt)
            row = result.fetchone()
            if row is None:
                return None

            kb_ids = self._parse_pg_array(row.knowledge_base_ids)
            return SimpleNamespace(
                id=row.id,
                conversation_id=row.conversation_id,
                role=row.role,
                content=row.content,
                model_name=row.model_name,
                knowledge_base_ids=kb_ids,
                created_at=row.created_at,
                is_deleted=row.is_deleted,
            )
        except Exception as e:
            logger.error(f"查询消息失败: {str(e)}", exc_info=True)
            raise

    @staticmethod
    def _format_pg_array(value) -> str:
        """将 Python 列表格式化为 PostgreSQL 数组字面量，用于原生 SQL INSERT

        例如 ['kb-1', 'kb-2'] → '{"kb-1","kb-2"}'::varchar[]
        由于 KingBase 兼容补丁禁用了 asyncpg 的类型编解码器，
        无法通过参数化查询绑定 varchar[] 类型，因此将数组值
        直接嵌入 SQL 字符串，绕过 asyncpg 的类型自省机制。
        """
        if value is None or (isinstance(value, list) and len(value) == 0):
            return 'NULL'
        if isinstance(value, list):
            # 转义双引号和反斜杠，防止 SQL 注入
            escaped = [v.replace('\\', '\\\\').replace('"', '\\"') for v in value]
            items = ','.join(f'"{e}"' for e in escaped)
            return f"'{{{items}}}'::varchar[]"
        # 兜底：如果是字符串，直接当 NULL 处理
        return 'NULL'

    async def create(self, message: Message) -> Message:
        """插入消息记录

        使用原生 SQL INSERT 代替 ORM add/flush，将 knowledge_base_ids
        以 PostgreSQL 数组字面量的形式直接嵌入 SQL，避免 asyncpg
        因 KingBase 兼容补丁无法解析 varchar[] 参数类型的问题。
        """
        kb_sql = self._format_pg_array(message.knowledge_base_ids)

        insert_sql = text(f"""
            INSERT INTO messages (id, conversation_id, role, content, model_name, knowledge_base_ids, is_deleted)
            VALUES (:id, :conversation_id, :role, :content, :model_name, {kb_sql}, :is_deleted)
        """)

        await self.db.execute(insert_sql, {
            "id": message.id,
            "conversation_id": message.conversation_id,
            "role": message.role,
            "content": message.content,
            "model_name": message.model_name,
            "is_deleted": message.is_deleted,
        })

        return message
