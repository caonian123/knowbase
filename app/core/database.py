import re
import logging
import sys
import types

# =============================================
# 终极 KingbaseES 兼容性补丁！
# 在任何模块导入 asyncpg 之前就修复它！
# =============================================
try:
    import asyncpg
    import asyncpg.introspection
    import asyncpg.connection
    import asyncpg.exceptions
    
    logger = logging.getLogger(__name__)
    logger.info("=" * 60)
    logger.info("Applying ULTIMATE asyncpg-KingbaseES compatibility patches")
    logger.info("=" * 60)
    
    # 1. set_type_codec 改为 try-catch 版本，成功则注册，失败则跳过
    _original_set_type_codec = asyncpg.connection.Connection.set_type_codec
    
    async def _safe_set_type_codec(self, typename, *, schema='pg_catalog',
                                   encoder=None, decoder=None, format='text'):
        try:
            return await _original_set_type_codec(self, typename, schema=schema,
                                                  encoder=encoder, decoder=decoder, format=format)
        except Exception as e:
            logger.debug(f"Skipping set_type_codec for {typename} (schema={schema}): {e}")
            return None
    
    asyncpg.connection.Connection.set_type_codec = _safe_set_type_codec
    logger.info("✓ Patched Connection.set_type_codec with safe fallback")
    
    # 2. 修复 _introspect_types
    _original__introspect_types = asyncpg.connection.Connection._introspect_types
    
    async def _patched__introspect_types(self, *args, **kwargs):
        try:
            return await _original__introspect_types(self, *args, **kwargs)
        except Exception as e:
            logger.warning(f"Ignoring _introspect_types error: {e}")
            class DummyIntroStmt:
                name = None
            return {}, DummyIntroStmt()
    
    asyncpg.connection.Connection._introspect_types = _patched__introspect_types
    logger.info("✓ Patched Connection._introspect_types")
    
    # 3. 修复 introspection 函数
    _original_is_scalar_type = asyncpg.introspection.is_scalar_type
    _original_is_composite_type = asyncpg.introspection.is_composite_type
    
    def _patched_is_scalar_type(typeinfo):
        try:
            return _original_is_scalar_type(typeinfo)
        except KeyError:
            return False
    
    def _patched_is_composite_type(typeinfo):
        try:
            return _original_is_composite_type(typeinfo)
        except KeyError:
            return False
    
    asyncpg.introspection.is_scalar_type = _patched_is_scalar_type
    asyncpg.introspection.is_composite_type = _patched_is_composite_type
    logger.info("✓ Patched introspection.is_scalar_type/is_composite_type")
    
    logger.info("=" * 60)
    logger.info("ULTIMATE asyncpg patches applied successfully!")
    logger.info("=" * 60)
    
except Exception as e:
    print(f"Error applying asyncpg patches: {e}")
    import traceback
    traceback.print_exc()

import json as _json

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy import event, Text, MetaData
from sqlalchemy.types import TypeDecorator
from sqlalchemy.dialects.postgresql.base import PGDialect


class JSONEncodedList(TypeDecorator):
    """以 TEXT 存储的 JSON 数组类型，替代 ARRAY(String) 以兼容 KingbaseES。
    Python 侧为 list[str]，数据库侧为 TEXT 存储的 JSON 字符串。
    """
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return _json.dumps(value, ensure_ascii=False)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, list):
            return value
        try:
            return _json.loads(value)
        except (ValueError, TypeError):
            return []

from app.core.config import settings

logger = logging.getLogger(__name__)

# ========== KingbaseES 版本兼容性补丁 ==========
_original_get_server_version_info = PGDialect._get_server_version_info

def _kingbase_server_version_info(self, connection):
    try:
        return _original_get_server_version_info(self, connection)
    except AssertionError:
        v = connection.exec_driver_sql("SELECT VERSION()").scalar()
        m = re.match(r'KingbaseES V(\d+)R(\d+)C(\d+)B(\d+)', v)
        if m:
            return tuple(int(x) for x in m.groups())
        raise

PGDialect._get_server_version_info = _kingbase_server_version_info
# ==================================================

# ========== 禁用 SQLAlchemy 的 asyncpg JSON 编解码器 ==========
try:
    from sqlalchemy.dialects.postgresql import asyncpg as sa_asyncpg
    
    async def _dummy_setup_asyncpg_json_codec(conn):
        logger.debug("NO-OP setup_asyncpg_json_codec called")
        pass
    
    if hasattr(sa_asyncpg, 'AsyncAdapt_asyncpg_dbapi'):
        if hasattr(sa_asyncpg.AsyncAdapt_asyncpg_dbapi, 'setup_asyncpg_json_codec'):
            sa_asyncpg.AsyncAdapt_asyncpg_dbapi.setup_asyncpg_json_codec = _dummy_setup_asyncpg_json_codec
            logger.info("✓ Disabled setup_asyncpg_json_codec")
        
        if hasattr(sa_asyncpg.AsyncAdapt_asyncpg_dbapi, 'on_connect'):
            # 删除 on_connect 属性
            delattr(sa_asyncpg.AsyncAdapt_asyncpg_dbapi, 'on_connect')
            logger.info("✓ Removed on_connect from AsyncAdapt_asyncpg_dbapi")
    
    if hasattr(sa_asyncpg, 'AsyncAdapt_asyncpg_connection'):
        if hasattr(sa_asyncpg.AsyncAdapt_asyncpg_connection, '_setup_cursor_type_codecs'):
            sa_asyncpg.AsyncAdapt_asyncpg_connection._setup_cursor_type_codecs = _dummy_setup_asyncpg_json_codec
            logger.info("✓ Disabled _setup_cursor_type_codecs")
    
    logger.info("✓ All SQLAlchemy asyncpg patches applied!")
    
except Exception as e:
    logger.warning(f"Could not patch SQLAlchemy asyncpg dialect: {e}")

# KingbaseES 基于 PostgreSQL，使用 postgresql+asyncpg 驱动
db_url = settings.DATABASE_URL
if db_url.startswith("mysql+"):
    db_url = db_url.replace("mysql+pymysql", "postgresql+asyncpg")

# 创建异步引擎，指定 schema (search_path)
# 重要：必须显式将 pg_catalog 放在用户 schema 之后！
# 否则 PostgreSQL/KingbaseES 会隐式先搜索 pg_catalog，
# 导致系统视图（如 sys_roles）覆盖用户同名表
_search_path = f"{settings.DB_SCHEMA},pg_catalog"
engine = create_async_engine(
    db_url,
    echo=settings.DB_ECHO,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=40,
    pool_timeout=30,
    pool_recycle=1800,
    connect_args={
        "server_settings": {"search_path": _search_path}
    }
)

# 创建会话工厂
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

# 声明基类
# 重要：必须指定 schema，否则 KingbaseES 系统视图（如 sys_catalog.sys_roles）
# 会遮蔽用户同名表，导致查询到错误的表结构
metadata = MetaData(schema=settings.DB_SCHEMA)
Base = declarative_base(metadata=metadata)


async def get_db():
    """数据库会话依赖"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
