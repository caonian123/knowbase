#!/usr/bin/env python3
"""测试会话详情功能，查看具体错误"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

async def test_conversation_detail():
    from app.core.database import AsyncSessionLocal
    from app.repositories.conversation_repository import ConversationRepository
    from app.repositories.message_repository import MessageRepository
    from app.services.conversation_service import ConversationService
    
    try:
        async with AsyncSessionLocal() as db:
            print("Testing conversation repository...")
            conv_repo = ConversationRepository(db)
            msg_repo = MessageRepository(db)
            
            # 随便用一个用户id
            test_user_id = "user-12345"
            
            print("\nTesting create conversation...")
            service = ConversationService(conv_repo, msg_repo)
            
            print("\nTesting list conversations...")
            conversations, total = await service.list_conversations(test_user_id)
            print(f"Found {total} conversations")
            
            if conversations:
                print(f"\nFirst conversation: {conversations[0].id}")
                conv_id = conversations[0].id
                print(f"\nTesting get conversation: {conv_id}")
                conv = await service.get_conversation(conv_id, test_user_id)
                print(f"Got conversation: {conv.title}")
                
                print(f"\nTesting get messages for conversation: {conv_id}")
                messages = await service.get_conversation_messages(conv_id, test_user_id)
                print(f"Got {len(messages)} messages")
                
                for msg in messages:
                    print(f"  - Message: {msg.id}, role: {msg.role}")
                
    except Exception as e:
        print(f"\nError: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_conversation_detail())
