"""
IPFilterService 功能验证脚本

启动 Redis 连接 → 逐项验证 IPFilterService 核心功能 → 输出检测报告
"""

import asyncio
import os
import sys
import time
from typing import List, Tuple

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import redis.asyncio as aioredis


# ==================== 常量 ====================

REDIS_URL = "redis://10.32.8.192:6379/0"
REDIS_KEYS = [
    "auth:blacklist:ips:exact",
    "auth:blacklist:ips:cidr",
    "auth:whitelist:ips:exact",
    "auth:whitelist:ips:cidr",
]

# 验证结果记录
results: List[Tuple[str, bool, str]] = []


def record(name: str, passed: bool, detail: str = ""):
    results.append((name, passed, detail))
    status = "PASS" if passed else "FAIL"
    print(f"  [{status}] {name}" + (f" — {detail}" if detail else ""))


# ==================== 第一阶段：服务启动与连通性检测 ====================


async def check_redis_connection() -> aioredis.Redis:
    """检测 Redis 连通性"""
    print("\n━━━ 第一阶段：服务启动与连通性检测 ━━━")

    try:
        r = aioredis.from_url(REDIS_URL, decode_responses=True)
        start = time.monotonic()
        pong = await r.ping()
        latency = (time.monotonic() - start) * 1000
        record("Redis 连通性", pong, f"latency={latency:.1f}ms")

        info = await r.info("server")
        record("Redis 版本", True, f"v{info.get('redis_version', 'unknown')}")
        return r
    except Exception as e:
        record("Redis 连通性", False, str(e))
        return None


# ==================== 第二阶段：IPFilterService 类状态检测 ====================


async def check_class_availability():
    """检测 IPFilterService 类是否可正常加载和实例化"""
    print("\n━━━ 第二阶段：IPFilterService 类状态检测 ━━━")

    # 1. 模块导入
    try:
        from app.services.ip_filter_service import IPFilterService
        record("模块导入", True)
    except Exception as e:
        record("模块导入", False, str(e))
        return None

    # 2. 类实例化（无 DB）
    try:
        svc = IPFilterService(db=None)
        record("类实例化 (无DB)", True)
    except Exception as e:
        record("类实例化 (无DB)", False, str(e))
        return None

    # 3. 静态方法可用性
    try:
        assert IPFilterService._is_cidr("192.168.1.0/24") is True
        assert IPFilterService._is_cidr("192.168.1.1") is False
        record("静态方法 _is_cidr", True)
    except Exception as e:
        record("静态方法 _is_cidr", False, str(e))

    try:
        assert IPFilterService._match_ip("192.168.1.100", "192.168.1.0/24") is True
        assert IPFilterService._match_ip("192.168.2.1", "192.168.1.0/24") is False
        assert IPFilterService._match_ip("192.168.1.1", "192.168.1.1") is True
        record("静态方法 _match_ip", True)
    except Exception as e:
        record("静态方法 _match_ip", False, str(e))

    # 4. Redis 连接获取
    try:
        redis = await svc._get_redis()
        assert redis is not None
        await redis.ping()
        record("内部 Redis 连接获取", True)
    except Exception as e:
        record("内部 Redis 连接获取", False, str(e))

    return svc


# ==================== 第三阶段：黑名单功能验证 ====================


async def check_blacklist(svc, redis: aioredis.Redis):
    """验证黑名单功能"""
    print("\n━━━ 第三阶段：黑名单功能验证 ━━━")

    # 清理旧数据
    for key in REDIS_KEYS:
        await redis.delete(key)

    # 1. 精确IP黑名单
    await redis.sadd("auth:blacklist:ips:exact", "203.0.113.1", "198.51.100.7")

    is_black, reason = await svc.is_blacklisted("203.0.113.1")
    record("黑名单-精确IP命中", is_black is True and "exact" in reason)

    is_black2, _ = await svc.is_blacklisted("203.0.113.2")
    record("黑名单-精确IP未命中", is_black2 is False)

    # 2. CIDR黑名单
    await redis.sadd("auth:blacklist:ips:cidr", "10.0.0.0/8", "172.16.0.0/12")

    is_black3, reason3 = await svc.is_blacklisted("10.32.8.192")
    record("黑名单-CIDR命中 (/8)", is_black3 is True and "CIDR" in reason3)

    is_black4, _ = await svc.is_blacklisted("172.20.5.10")
    record("黑名单-CIDR命中 (/12)", is_black4 is True)

    is_black5, _ = await svc.is_blacklisted("8.8.8.8")
    record("黑名单-CIDR未命中", is_black5 is False)

    # 3. 精确IP优先于CIDR
    await redis.sadd("auth:blacklist:ips:exact", "10.0.0.1")
    is_black6, reason6 = await svc.is_blacklisted("10.0.0.1")
    record("黑名单-精确匹配优先于CIDR", is_black6 is True and "exact" in reason6)

    # 4. 多CIDR规则遍历
    await redis.sadd("auth:blacklist:ips:cidr", "192.168.0.0/16")
    is_black7, reason7 = await svc.is_blacklisted("192.168.99.99")
    record("黑名单-多CIDR规则遍历", is_black7 is True)

    # 清理
    for key in REDIS_KEYS:
        await redis.delete(key)


# ==================== 第四阶段：白名单功能验证 ====================


async def check_whitelist(svc, redis: aioredis.Redis):
    """验证白名单功能"""
    print("\n━━━ 第四阶段：白名单功能验证 ━━━")

    for key in REDIS_KEYS:
        await redis.delete(key)

    # 1. 精确IP白名单
    await redis.sadd("auth:whitelist:ips:exact", "10.0.0.1", "10.0.0.2")

    is_white1 = await svc.is_whitelisted("10.0.0.1")
    record("白名单-精确IP命中", is_white1 is True)

    is_white2 = await svc.is_whitelisted("10.0.0.3")
    record("白名单-精确IP未命中", is_white2 is False)

    # 2. CIDR白名单
    await redis.sadd("auth:whitelist:ips:cidr", "10.0.0.0/8")

    is_white3 = await svc.is_whitelisted("10.32.8.192")
    record("白名单-CIDR命中", is_white3 is True)

    is_white4 = await svc.is_whitelisted("192.168.1.1")
    record("白名单-CIDR未命中", is_white4 is False)

    # 清理
    for key in REDIS_KEYS:
        await redis.delete(key)


# ==================== 第五阶段：综合 is_allowed 逻辑验证 ====================


async def check_is_allowed(svc, redis: aioredis.Redis):
    """验证综合 is_allowed 逻辑"""
    print("\n━━━ 第五阶段：综合 is_allowed 逻辑验证 ━━━")

    for key in REDIS_KEYS:
        await redis.delete(key)

    # 1. 默认模式（无黑名单=放行）
    allowed1, reason1 = await svc.is_allowed("8.8.8.8", whitelist_enabled=False)
    record("默认模式-无黑名单放行", allowed1 is True and reason1 == "OK")

    # 2. 黑名单拦截
    await redis.sadd("auth:blacklist:ips:exact", "8.8.8.8")
    allowed2, reason2 = await svc.is_allowed("8.8.8.8", whitelist_enabled=False)
    record("黑名单拦截", allowed2 is False)

    # 3. 白名单模式（未在白名单=拒绝）
    for key in REDIS_KEYS:
        await redis.delete(key)
    await redis.sadd("auth:whitelist:ips:exact", "10.0.0.1")

    allowed3, reason3 = await svc.is_allowed("10.0.0.2", whitelist_enabled=True)
    record("白名单模式-未在白名单拒绝", allowed3 is False and "whitelist" in reason3.lower())

    # 4. 白名单模式（在白名单=放行）
    allowed4, _ = await svc.is_allowed("10.0.0.1", whitelist_enabled=True)
    record("白名单模式-在白名单放行", allowed4 is True)

    # 5. 黑名单优先于白名单
    await redis.sadd("auth:blacklist:ips:exact", "10.0.0.1")
    allowed5, reason5 = await svc.is_allowed("10.0.0.1", whitelist_enabled=True)
    record("黑名单优先于白名单", allowed5 is False and "blacklist" in reason5)

    # 6. CIDR黑名单 + 白名单模式混合
    for key in REDIS_KEYS:
        await redis.delete(key)
    await redis.sadd("auth:whitelist:ips:cidr", "10.0.0.0/8")
    await redis.sadd("auth:blacklist:ips:cidr", "10.0.0.0/24")

    allowed6a, _ = await svc.is_allowed("10.0.0.5", whitelist_enabled=True)
    allowed6b, _ = await svc.is_allowed("10.1.0.1", whitelist_enabled=True)
    record("CIDR混合-黑名单精确拦截+白名单放行", allowed6a is False and allowed6b is True)

    # 清理
    for key in REDIS_KEYS:
        await redis.delete(key)


# ==================== 第六阶段：边界条件与异常处理 ====================


async def check_edge_cases(svc, redis: aioredis.Redis):
    """验证边界条件"""
    print("\n━━━ 第六阶段：边界条件与异常处理 ━━━")

    for key in REDIS_KEYS:
        await redis.delete(key)

    # 1. 空黑名单集合
    is_black, _ = await svc.is_blacklisted("1.2.3.4")
    record("空黑名单-返回未命中", is_black is False)

    # 2. 空白名单集合
    is_white = await svc.is_whitelisted("1.2.3.4")
    record("空白名单-返回False", is_white is False)

    # 3. 无效IP格式
    is_match = svc._match_ip("not-an-ip", "10.0.0.0/8")
    record("无效IP-_match_ip返回False", is_match is False)

    # 4. 无效CIDR格式
    is_match2 = svc._match_ip("10.0.0.1", "not-cidr")
    record("无效CIDR-_match_ip返回False", is_match2 is False)

    # 5. _is_cidr 边界
    record("_is_cidr-空字符串", svc._is_cidr("") is False)
    record("_is_cidr-纯数字", svc._is_cidr("12345") is False)
    record("_is_cidr-IPv6 CIDR", svc._is_cidr("2001:db8::/32") is True)
    record("_is_cidr-IPv6精确(无/)", svc._is_cidr("2001:db8::1") is False)

    # 6. /32 单主机CIDR
    await redis.sadd("auth:blacklist:ips:cidr", "192.168.1.1/32")
    is_black2, _ = await svc.is_blacklisted("192.168.1.1")
    is_black3, _ = await svc.is_blacklisted("192.168.1.2")
    record("/32单主机CIDR-精确匹配", is_black2 is True and is_black3 is False)

    # 7. 回环地址
    is_loopback = svc._match_ip("127.0.0.1", "127.0.0.0/8")
    record("回环地址-CIDR匹配", is_loopback is True)

    # 清理
    for key in REDIS_KEYS:
        await redis.delete(key)


# ==================== 第七阶段：性能基准 ====================


async def check_performance(svc, redis: aioredis.Redis):
    """性能基准测试"""
    print("\n━━━ 第七阶段：性能基准 ━━━")

    for key in REDIS_KEYS:
        await redis.delete(key)

    # 准备测试数据
    await redis.sadd("auth:blacklist:ips:exact", *["203.0.113." + str(i) for i in range(1, 51)])
    await redis.sadd("auth:blacklist:ips:cidr", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    await redis.sadd("auth:whitelist:ips:exact", "10.0.0.1")
    await redis.sadd("auth:whitelist:ips:cidr", "10.0.0.0/8")

    # 测试 is_blacklisted 吞吐
    iterations = 200
    start = time.monotonic()
    for _ in range(iterations):
        await svc.is_blacklisted("8.8.8.8")
    elapsed = (time.monotonic() - start) * 1000
    avg = elapsed / iterations
    record(f"is_blacklisted 吞吐 ({iterations}次)", avg < 100, f"avg={avg:.2f}ms/call")

    # 测试 is_allowed 吞吐
    start = time.monotonic()
    for _ in range(iterations):
        await svc.is_allowed("8.8.8.8", whitelist_enabled=False)
    elapsed2 = (time.monotonic() - start) * 1000
    avg2 = elapsed2 / iterations
    record(f"is_allowed 吞吐 ({iterations}次)", avg2 < 120, f"avg={avg2:.2f}ms/call")

    # 清理
    for key in REDIS_KEYS:
        await redis.delete(key)


# ==================== 报告输出 ====================


def print_report():
    """输出最终报告"""
    print("\n" + "=" * 60)
    print("         IPFilterService 功能验证报告")
    print("=" * 60)

    total = len(results)
    passed = sum(1 for _, p, _ in results if p)
    failed = total - passed

    print(f"\n  总计: {total} 项 | 通过: {passed} | 失败: {failed}")

    if failed > 0:
        print("\n  ❌ 失败项:")
        for name, p, detail in results:
            if not p:
                print(f"    - {name}: {detail}")

    status = "✅ 正常启用" if failed == 0 else "❌ 存在异常"
    print(f"\n  IPFilterService 运行状态: {status}")
    print("=" * 60)

    return failed == 0


# ==================== 主流程 ====================


async def main():
    print("=" * 60)
    print("    IPFilterService 功能验证脚本")
    print("=" * 60)

    # 第一阶段：Redis 连通性
    redis = await check_redis_connection()
    if redis is None:
        print("\n❌ Redis 不可用，无法继续验证")
        sys.exit(1)

    try:
        # 第二阶段：类状态检测
        svc = await check_class_availability()
        if svc is None:
            print("\n❌ IPFilterService 类加载失败，无法继续验证")
            sys.exit(1)

        # 重置内部 Redis 单例以使用直接连接
        import app.core.redis_client as rc
        rc._redis_pool = redis

        # 第三~七阶段
        await check_blacklist(svc, redis)
        await check_whitelist(svc, redis)
        await check_is_allowed(svc, redis)
        await check_edge_cases(svc, redis)
        await check_performance(svc, redis)

    finally:
        await redis.aclose()

    # 输出报告
    ok = print_report()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    asyncio.run(main())
