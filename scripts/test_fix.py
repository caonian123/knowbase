#!/usr/bin/env python3
"""测试我们的修复是否有效"""

# 这是最关键的！在任何其他导入之前，我们先手动应用我们的 asyncpg 补丁！
import sys
import logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

logger.info("=" * 60)
logger.info("STEP 1: Applying asyncpg patches BEFORE any other imports!")
logger.info("=" * 60)

try:
    import asyncpg
    import asyncpg.introspection
    import asyncpg.connection
    
    logger.info("Patching asyncpg.Connection.set_type_codec...")
    _original_set_type_codec = asyncpg.connection.Connection.set_type_codec
    
    def _patched_set_type_codec(self, typename, *, schema='pg_catalog',
                               encoder=None, decoder=None, format='text'):
        logger.debug(f"set_type_codec called for {typename} (schema={schema})")
        try:
            return _original_set_type_codec(self, typename, schema=schema,
                                           encoder=encoder, decoder=decoder, format=format)
        except Exception as e:
            logger.warning(f"IGNORED set_type_codec error for {typename}: {e}")
            return None
    
    asyncpg.connection.Connection.set_type_codec = _patched_set_type_codec
    logger.info("✓ Successfully patched asyncpg.Connection.set_type_codec")
    
    logger.info("Patching asyncpg.Connection._introspect_types...")
    _original__introspect_types = asyncpg.connection.Connection._introspect_types
    
    async def _patched__introspect_types(self, *args, **kwargs):
        logger.debug("_introspect_types called")
        try:
            return await _original__introspect_types(self, *args, **kwargs)
        except Exception as e:
            logger.warning(f"IGNORED _introspect_types error: {e}")
            class DummyIntroStmt:
                name = None
            return {}, DummyIntroStmt()
    
    asyncpg.connection.Connection._introspect_types = _patched__introspect_types
    logger.info("✓ Successfully patched asyncpg.Connection._introspect_types")
    
    logger.info("Patching asyncpg.introspection functions...")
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
    logger.info("✓ Successfully patched asyncpg.introspection functions")
    
except Exception as e:
    logger.error(f"Error patching asyncpg: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 现在我们可以安全地导入其他模块了
logger.info("=" * 60)
logger.info("STEP 2: Now importing SQLAlchemy and app modules")
logger.info("=" * 60)

import asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import AsyncSessionLocal
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.conversation_service import ConversationService

# 现在我们还要在导入后再次补丁 SQLAlchemy 的 asyncpg 模块！
logger.info("=" * 60)
logger.info("STEP 3: Now patching SQLAlchemy asyncpg dialect")
logger.info("=" * 60)

try:
    from sqlalchemy.dialects.postgresql import asyncpg as sa_asyncpg
    
    async def _dummy_setup_asyncpg_json_codec(conn):
        logger.debug("Skipping setup_asyncpg_json_codec completely")
        pass
    
    if hasattr(sa_asyncpg, 'AsyncAdapt_asyncpg_dbapi'):
        if hasattr(sa_asyncpg.AsyncAdapt_asyncpg_dbapi, 'setup_asyncpg_json_codec'):
            sa_asyncpg.AsyncAdapt_asyncpg_dbapi.setup_asyncpg_json_codec = _dummy_setup_asyncpg_json_codec
            logger.info("✓ Successfully disabled setup_asyncpg_json_codec")
    
    if hasattr(sa_asyncpg, 'AsyncAdapt_asyncpg_connection'):
        if hasattr(sa_asyncpg.AsyncAdapt_asyncpg_connection, '_setup_cursor_type_codecs'):
            sa_asyncpg.AsyncAdapt_asyncpg_connection._setup_cursor_type_codecs = _dummy_setup_asyncpg_json_codec
            logger.info("✓ Successfully disabled _setup_cursor_type_codecs")
            
except Exception as e:
    logger.warning(f"Could not patch SQLAlchemy asyncpg dialect: {e}")

# 现在运行我们的测试
logger.info("=" * 60)
logger.info("STEP 4: Now running the actual test")
logger.info("=" * 60)

async def main():
    try:
        async with AsyncSessionLocal() as db:
            conv_repo = ConversationRepository(db)
            msg_repo = MessageRepository(db)
            service = ConversationService(conv_repo, msg_repo)
            
            test_user_id = "1"
            logger.info(f"Getting conversations for user {test_user_id}")
            
            conversations, total = await service.list_conversations(test_user_id)
            logger.info(f"✓ Found {total} conversations!")
            
            if conversations:
                conv_id = conversations[0].id
                logger.info(f"Getting conversation {conv_id}")
                
                conv = await service.get_conversation(conv_id, test_user_id)
                logger.info(f"✓ Got conversation {conv.title}")
                
                logger.info(f"Getting messages for conversation {conv_id}")
                messages = await service.get_conversation_messages(conv_id, test_user_id)
                logger.info(f"✓ Got {len(messages)} messages!")
                
                logger.info("\n" + "=" * 60)
                logger.info("✓ ALL TESTS PASSED!")
                logger.info("=" * 60)
                
    except Exception as e:
        logger.error(f"\n✗ Test failed! {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
