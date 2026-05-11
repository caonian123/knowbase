"""
审计日志热数据迁移脚本
将过期的热数据迁移到归档表
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import text, select, delete

from app.core.database import AsyncSessionLocal, engine
from app.models.audit_log_hot import AuditLogHot
from app.workers import AuditLogArchiver

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def migrate_hot_data(days_old: int = 7):
    """
    迁移热数据到归档表
    :param days_old: 保留天数，默认保留最近7天
    """
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_old)
    logger.info(f"Starting hot data migration, cutoff date: {cutoff_date}")

    async with AsyncSessionLocal() as db:
        # 查询需要迁移的数据
        result = await db.execute(
            select(AuditLogHot).where(AuditLogHot.created_at < cutoff_date)
        )
        logs_to_migrate = result.scalars().all()

        if not logs_to_migrate:
            logger.info("No data to migrate")
            return

        logger.info(f"Found {len(logs_to_migrate)} records to migrate")

        # 使用归档器迁移数据
        archiver = AuditLogArchiver()
        try:
            # 先确保归档表存在
            await archiver.create_archive_tables()

            # 迁移数据
            migrated_count = 0
            for log in logs_to_migrate:
                # 构建归档数据
                archive_data = {
                    "request_id": log.request_id,
                    "timestamp": log.timestamp,
                    "client_ip": log.client_ip,
                    "user_id": log.user_id,
                    "username": log.username,
                    "method": log.method,
                    "path": log.path,
                    "query_string": "",
                    "status_code": log.status_code,
                    "response_time": log.response_time,
                    "request_size": log.request_size,
                    "response_size": log.response_size,
                    "user_agent": log.user_agent,
                    "referer": "",
                    "headers_hash": "",
                    "body_hash": "",
                    "error_message": log.error_message,
                    "auth_type": log.auth_type,
                    "phase": log.phase,
                    "module": log.module,
                }
                await archiver.archive_record(archive_data)
                migrated_count += 1

            # 删除已迁移的热数据
            await db.execute(
                delete(AuditLogHot).where(AuditLogHot.created_at < cutoff_date)
            )
            await db.commit()

            logger.info(f"Migration completed: {migrated_count} records moved to archive")

        except Exception as e:
            await db.rollback()
            logger.error(f"Migration failed: {e}", exc_info=True)
            raise


if __name__ == "__main__":
    import sys
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    asyncio.run(migrate_hot_data(days))
