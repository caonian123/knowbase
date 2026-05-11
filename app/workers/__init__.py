"""审计日志消费者 Worker

P2 #28 修复：实现独立的 audit-worker 服务
消费 Redis Stream 中的审计日志，持久化写入 PostgreSQL 和 Elasticsearch。

数据生命周期：
1. AuditLogMiddleware → Redis Stream（audit:logs_stream）
2. audit-worker 消费 → 写入 PostgreSQL（热数据）+ ES（全文检索）
3. PostgreSQL 热数据 7 天 → 分区表 180 天归档
4. ES 30 天 ILM 自动清理

启动方式：
  python -m app.workers.audit_worker
  或通过 main.py lifespan 中的后台任务启动
"""
import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Optional

from app.core.redis_client import get_redis, close_redis
from app.core.elasticsearch import get_es_client
from app.core.config import settings

logger = logging.getLogger(__name__)

# Redis Stream 消费者组配置
CONSUMER_GROUP = "audit-workers"
CONSUMER_NAME = f"worker-{id}"  # 每个 worker 实例唯一
STREAM_KEY = "audit:logs_stream"

# 批量读取配置
BATCH_SIZE = 100
BLOCK_MS = 2000  # 阻塞等待新消息的毫秒数
MAX_PENDING_ACK_TIMEOUT = 300000  # 5分钟未确认的消息视为待重处理


class AuditWorker:
    """审计日志消费者 Worker

    从 Redis Stream 读取审计日志，写入 PostgreSQL + Elasticsearch。
    支持多实例部署（消费者组模式），每条消息仅被一个 worker 消费。
    """

    def __init__(self):
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._consumer_name = f"worker-{id(self)}"

    async def start(self):
        """启动 worker"""
        if self._running:
            return

        self._running = True
        redis = await get_redis()

        # 创建消费者组（如果不存在）
        try:
            await redis.xgroup_create(
                name=STREAM_KEY,
                groupname=CONSUMER_GROUP,
                id="0",
                mkstream=True,
            )
        except Exception as e:
            # BUSYGROUP: Consumer Group name already exists → 忽略
            if "BUSYGROUP" not in str(e):
                logger.warning(f"Failed to create consumer group: {e}")

        self._task = asyncio.create_task(self._consume_loop())
        logger.info(f"AuditWorker started: consumer={self._consumer_name}")

    async def stop(self):
        """停止 worker"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("AuditWorker stopped")

    async def _consume_loop(self):
        """消费循环"""
        redis = await get_redis()

        while self._running:
            try:
                # 从 Stream 读取消息
                messages = await redis.xreadgroup(
                    groupname=CONSUMER_GROUP,
                    consumername=self._consumer_name,
                    streams={STREAM_KEY: ">"},
                    count=BATCH_SIZE,
                    block=BLOCK_MS,
                )

                if not messages:
                    continue

                # 处理消息
                for stream_name, entries in messages:
                    for message_id, fields in entries:
                        try:
                            await self._process_message(fields)
                            # 确认消息
                            await redis.xack(STREAM_KEY, CONSUMER_GROUP, message_id)
                        except Exception as e:
                            logger.error(f"Failed to process audit message {message_id}: {e}")

                # 定期清理超时未确认的消息
                await self._claim_pending_messages(redis)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"AuditWorker consume error: {e}")
                await asyncio.sleep(1)

    async def _process_message(self, fields: dict):
        """处理单条审计日志消息，写入 PostgreSQL + ES"""
        # 字段解码（Redis Stream 存储的是字符串）
        decoded = {}
        for k, v in fields.items():
            if isinstance(k, bytes):
                k = k.decode("utf-8")
            if isinstance(v, bytes):
                v = v.decode("utf-8")
            decoded[k] = v

        # 写入 PostgreSQL
        await self._write_to_postgresql(decoded)

        # 写入 Elasticsearch
        await self._write_to_elasticsearch(decoded)

    async def _write_to_postgresql(self, log_data: dict):
        """写入 PostgreSQL 审计日志表"""
        try:
            from app.core.database import AsyncSessionLocal
            from app.models.auth_log import AuthLog

            async with AsyncSessionLocal() as db:
                auth_log = AuthLog(
                    user_id=log_data.get("user_id") or None,
                    auth_type=log_data.get("auth_type") or "unknown",
                    ip_address=log_data.get("client_ip"),
                    user_agent=log_data.get("user_agent"),
                    request_path=log_data.get("path"),
                    status="success" if int(log_data.get("status_code", 500)) < 400 else "failure",
                    failure_reason=log_data.get("auth_type") if int(log_data.get("status_code", 500)) >= 400 else None,
                )
                db.add(auth_log)
                await db.commit()

        except Exception as e:
            logger.error(f"Failed to write audit log to PostgreSQL: {e}")

    async def _write_to_elasticsearch(self, log_data: dict):
        """写入 Elasticsearch 审计日志索引"""
        try:
            es = get_es_client()
            index_name = f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-{datetime.now(timezone.utc).strftime('%Y.%m.%d')}"
            await es.index(index=index_name, document=log_data)
        except Exception as e:
            logger.error(f"Failed to write audit log to ES: {e}")

    async def _claim_pending_messages(self, redis):
        """认领超时未确认的消息（其他 worker 崩溃后）"""
        try:
            # 查看待处理消息
            pending = await redis.xpending_range(
                name=STREAM_KEY,
                groupname=CONSUMER_GROUP,
                min="-",
                max="+",
                count=10,
            )

            if not pending:
                return

            now_ms = int(time.time() * 1000)
            stale_ids = []

            for entry in pending:
                # entry 格式: {'message_id': bytes, 'consumer': bytes, 'time_since_delivered': int, 'times_delivered': int}
                msg_id = entry.get("message_id", b"")
                if isinstance(msg_id, bytes):
                    msg_id = msg_id.decode("utf-8")

                time_since = entry.get("time_since_delivered", 0)
                if time_since > MAX_PENDING_ACK_TIMEOUT:
                    stale_ids.append(msg_id)

            if stale_ids:
                # 认领这些消息
                await redis.xclaim(
                    name=STREAM_KEY,
                    groupname=CONSUMER_GROUP,
                    consumername=self._consumer_name,
                    min_idle_time=MAX_PENDING_ACK_TIMEOUT,
                    message_ids=stale_ids,
                )
                logger.info(f"Claimed {len(stale_ids)} stale pending messages")

        except Exception as e:
            logger.debug(f"Pending messages check error: {e}")


class AuditLogArchiver:
    """审计日志归档任务

    定期将热数据从 audit_logs_hot 归档到分区表 audit_logs_archive。
    热数据保留 7 天，归档数据保留 180 天。
    """

    HOT_DATA_RETENTION_DAYS = 7
    ARCHIVE_RETENTION_DAYS = 180

    @staticmethod
    async def archive_hot_data():
        """将 7 天前的热数据迁移到归档表"""
        from app.core.database import AsyncSessionLocal
        from sqlalchemy import text

        try:
            async with AsyncSessionLocal() as db:
                await db.execute(text("""
                    INSERT INTO sys_audit_logs_archive 
                    (timestamp, request_id, method, path, status_code, response_time,
                     client_ip, user_id, username, auth_type, phase, module)
                    SELECT timestamp, request_id, method, path, status_code, response_time,
                           client_ip, user_id, username, auth_type, phase, module
                    FROM sys_audit_logs_hot
                    WHERE timestamp < NOW() - make_interval(days => :hot_days)
                """), {"hot_days": AuditLogArchiver.HOT_DATA_RETENTION_DAYS})

                await db.execute(text("""
                    DELETE FROM sys_audit_logs_hot
                    WHERE timestamp < NOW() - make_interval(days => :hot_days)
                """), {"hot_days": AuditLogArchiver.HOT_DATA_RETENTION_DAYS})

                await db.execute(text("""
                    DELETE FROM sys_audit_logs_archive
                    WHERE timestamp < NOW() - make_interval(days => :archive_days)
                """), {"archive_days": AuditLogArchiver.ARCHIVE_RETENTION_DAYS})

                await db.commit()
                logger.info("Audit log archiving completed")

        except Exception as e:
            logger.error(f"Audit log archiving failed: {e}")

    @staticmethod
    async def create_archive_tables():
        """创建归档表（如果不存在），结构与 AuditLogHot ORM 模型保持一致"""
        from app.core.database import AsyncSessionLocal
        from sqlalchemy import text

        try:
            async with AsyncSessionLocal() as db:
                await db.execute(text("""
                    CREATE TABLE IF NOT EXISTS sys_audit_logs_hot (
                        id BIGSERIAL PRIMARY KEY,
                        request_id VARCHAR(64) NOT NULL,
                        timestamp TIMESTAMPTZ NOT NULL,
                        client_ip INET NOT NULL,
                        user_id VARCHAR(64),
                        username VARCHAR(100),
                        method VARCHAR(10) NOT NULL,
                        path VARCHAR(500) NOT NULL,
                        query_string TEXT,
                        status_code INTEGER NOT NULL,
                        response_time INTEGER,
                        request_size INTEGER,
                        response_size INTEGER,
                        user_agent TEXT,
                        referer VARCHAR(500),
                        headers_hash VARCHAR(64),
                        body_hash VARCHAR(64),
                        error_message TEXT,
                        auth_type VARCHAR(20),
                        phase VARCHAR(20),
                        module VARCHAR(20),
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    )
                """))

                await db.execute(text("""
                    CREATE TABLE IF NOT EXISTS sys_audit_logs_archive (
                        id BIGSERIAL PRIMARY KEY,
                        request_id VARCHAR(64) NOT NULL,
                        timestamp TIMESTAMPTZ NOT NULL,
                        client_ip INET,
                        user_id VARCHAR(64),
                        username VARCHAR(100),
                        method VARCHAR(10) NOT NULL,
                        path VARCHAR(500) NOT NULL,
                        query_string TEXT,
                        status_code INTEGER,
                        response_time INTEGER,
                        request_size INTEGER,
                        response_size INTEGER,
                        user_agent TEXT,
                        referer VARCHAR(500),
                        headers_hash VARCHAR(64),
                        body_hash VARCHAR(64),
                        error_message TEXT,
                        auth_type VARCHAR(20),
                        phase VARCHAR(20),
                        module VARCHAR(20),
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    )
                """))

                await db.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_audit_hot_timestamp 
                    ON sys_audit_logs_hot (timestamp)
                """))
                await db.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_audit_hot_user_id 
                    ON sys_audit_logs_hot (user_id)
                """))
                await db.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_audit_archive_timestamp 
                    ON sys_audit_logs_archive (timestamp)
                """))

                await db.execute(text("""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM information_schema.columns
                            WHERE table_name = 'sys_audit_logs_hot' AND column_name = 'auth_type'
                        ) THEN
                            ALTER TABLE sys_audit_logs_hot ADD COLUMN auth_type VARCHAR(20);
                        END IF;
                        IF NOT EXISTS (
                            SELECT 1 FROM information_schema.columns
                            WHERE table_name = 'sys_audit_logs_archive' AND column_name = 'auth_type'
                        ) THEN
                            ALTER TABLE sys_audit_logs_archive ADD COLUMN auth_type VARCHAR(20);
                        END IF;
                    END$$;
                """))

                await db.commit()
                logger.info("Audit archive tables created/verified")

        except Exception as e:
            logger.error(f"Failed to create audit archive tables: {e}")


# 全局 worker 实例
audit_worker = AuditWorker()
