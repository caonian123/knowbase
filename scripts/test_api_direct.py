#!/usr/bin/env python3
"""直接测试会话详情 API，模拟前端请求"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

async def test_direct_api():
    """直接调用 API 逻辑，不通过 HTTP，方便调试"""
    from app.core.database import AsyncSessionLocal
    from app.repositories.conversation_repository import ConversationRepository
    from app.repositories.message_repository import MessageRepository
    from app.services.conversation_service import ConversationService
    from app.models.user import User
    
    print("=" * 60)
    print("开始直接测试 API 逻辑")
    print("=" * 60)
    
    try:
        async with AsyncSessionLocal() as db:
            conv_repo = ConversationRepository(db)
            msg_repo = MessageRepository(db)
            service = ConversationService(conv_repo, msg_repo)
            
            # 先获取所有会话，找到一个存在的会话 ID
            print("\n1. 先获取会话列表...")
            test_user_id = "1"  # 常用的测试用户 ID
            conversations, total = await service.list_conversations(test_user_id)
            print(f"   找到 {total} 个会话")
            
            if conversations:
                target_conv_id = conversations[0].id
                print(f"   使用会话 ID: {target_conv_id}")
            else:
                # 尝试使用用户提供的 ID
                target_conv_id = "conv-e1371c95"
                print(f"   没有找到会话，尝试使用 ID: {target_conv_id}")
            
            print(f"\n2. 尝试获取会话: {target_conv_id}")
            try:
                conv = await service.get_conversation(target_conv_id, test_user_id)
                print(f"   ✓ 获取会话成功: {conv.title}")
                
                print(f"\n3. 尝试获取消息...")
                messages = await service.get_conversation_messages(target_conv_id, test_user_id)
                print(f"   ✓ 获取到 {len(messages)} 条消息")
                
                for msg in messages:
                    print(f"     - {msg.role}: {msg.content[:50]}...")
                
            except Exception as e:
                print(f"   ✗ 错误: {type(e).__name__}: {e}")
                import traceback
                print(f"\n堆栈跟踪:\n{traceback.format_exc()}")
                
    except Exception as e:
        print(f"\n致命错误: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_direct_api())
