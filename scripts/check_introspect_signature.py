#!/usr/bin/env python3
"""检查 _introspect_types 的原始函数签名"""
import inspect
import asyncpg

def check_function_signature():
    # 获取原始方法
    conn_class = asyncpg.connection.Connection
    
    # 检查原始方法的签名
    if hasattr(conn_class, '_introspect_types'):
        func = getattr(conn_class, '_introspect_types')
        sig = inspect.signature(func)
        print(f"Original _introspect_types signature: {sig}")
        print(f"Parameters: {list(sig.parameters.keys())}")
        
        # 获取文档
        if hasattr(func, '__doc__') and func.__doc__:
            print(f"\nDocumentation:\n{func.__doc__}")
        
        return True
    else:
        print("Warning: _introspect_types not found!")
        return False

if __name__ == "__main__":
    check_function_signature()
