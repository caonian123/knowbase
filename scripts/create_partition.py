"""
数据库分区表创建脚本
为审计日志等大表创建分区
"""
import asyncio
import logging
from datetime import datetime, timedelta

from sqlalchemy import text

from app.core.database import engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def create_audit_log_partitions(months_ahead: int = 3):
    """
    为审计日志表创建月度分区
    :param months_ahead: 提前创建多少个月的分区
    """
    now = datetime.now()

    async with engine.begin() as conn:
        # 检查主表是否已分区
        check_sql = """
        SELECT EXISTS (
            SELECT 1 FROM pg_tables WHERE tablename = 'sys_audit_logs'
        );
        """
        result = await conn.execute(text(check_sql))
        if not result.scalar():
            logger.warning("sys_audit_logs table does not exist yet")
            return

        for i in range(months_ahead):
            # 计算分区月份
            partition_date = now + timedelta(days=30 * i)
            year = partition_date.year
            month = partition_date.month
            next_month = month + 1 if month < 12 else 1
            next_year = year if month < 12 else year + 1

            partition_name = f"sys_audit_logs_{year}_{month:02d}"
            start_date = f"{year}-{month:02d}-01"
            end_date = f"{next_year}-{next_month:02d}-01"

            # 检查分区是否已存在
            check_partition_sql = f"""
            SELECT EXISTS (
                SELECT 1 FROM pg_tables WHERE tablename = '{partition_name}'
            );
            """
            result = await conn.execute(text(check_partition_sql))
            if result.scalar():
                logger.info(f"Partition {partition_name} already exists")
                continue

            # 创建分区
            create_sql = f"""
            CREATE TABLE {partition_name} PARTITION OF sys_audit_logs
            FOR VALUES FROM ('{start_date}') TO ('{end_date}');
            """
            try:
                await conn.execute(text(create_sql))
                logger.info(f"Created partition: {partition_name}")
            except Exception as e:
                logger.error(f"Failed to create partition {partition_name}: {e}")

        logger.info("Partition creation completed")


async def create_archive_partitions(months_ahead: int = 3):
    """
    为归档表创建分区
    """
    now = datetime.now()

    async with engine.begin() as conn:
        for i in range(months_ahead):
            partition_date = now + timedelta(days=30 * i)
            year = partition_date.year
            month = partition_date.month

            table_name = f"sys_audit_logs_archive_{year}_{month:02d}"

            check_sql = f"""
            SELECT EXISTS (
                SELECT 1 FROM pg_tables WHERE tablename = '{table_name}'
            );
            """
            result = await conn.execute(text(check_sql))
            if result.scalar():
                logger.info(f"Archive table {table_name} already exists")
                continue

            create_sql = f"""
            CREATE TABLE {table_name} (
                id BIGSERIAL,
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
                phase VARCHAR(20),
                module VARCHAR(20),
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
            CREATE INDEX idx_{table_name}_request_id ON {table_name}(request_id);
            CREATE INDEX idx_{table_name}_timestamp ON {table_name}(timestamp);
            CREATE INDEX idx_{table_name}_client_ip ON {table_name}(client_ip);
            """
            try:
                await conn.execute(text(create_sql))
                logger.info(f"Created archive table: {table_name}")
            except Exception as e:
                logger.error(f"Failed to create archive table {table_name}: {e}")


if __name__ == "__main__":
    import sys
    months = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    asyncio.run(create_audit_log_partitions(months))
    asyncio.run(create_archive_partitions(months))
