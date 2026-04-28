#!/usr/bin/env python3
"""测试我们的终极修复方案"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

# 关键！我们要确保第一个导入的就是 app.core.database，这样它的补丁就会生效！
print("=" * 60)
print("IMPORTANT: First import app.core.database to apply patches!")
print("=" * 60)
from app.core.database import AsyncSessionLocal
import logging

# 设置日志
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

import asyncio

from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.conversation_service import ConversationService

logger.info("=" * 60)
logger.info("Starting test with ULTIMATE patches applied!")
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
                logger.info("✓ SUCCESS! ULTIMATE FIX WORKS!")
                logger.info("=" * 60)
            else:
                logger.info("No conversations found, but that's OK - we connected successfully!")
                logger.info("\n" + "=" * 60)
                logger.info("✓ SUCCESS! No errors when connecting to database!")
                logger.info("=" * 60)
                
    except Exception as e:
        logger.error(f"\n✗ FAILED! {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
