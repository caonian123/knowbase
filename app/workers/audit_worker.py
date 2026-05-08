"""audit-worker 独立启动入口

启动方式:
  python -m app.workers.audit_worker
"""
import asyncio
import logging
import signal
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    from app.workers import audit_worker, AuditLogArchiver

    # 创建归档表
    await AuditLogArchiver.create_archive_tables()

    # 启动 worker
    await audit_worker.start()

    # 定期执行归档任务（每小时一次）
    async def archive_loop():
        while True:
            await asyncio.sleep(3600)
            await AuditLogArchiver.archive_hot_data()

    archive_task = asyncio.create_task(archive_loop())

    # 等待退出信号
    stop_event = asyncio.Event()

    def signal_handler():
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, signal_handler)

    logger.info("AuditWorker running. Press Ctrl+C to stop.")
    await stop_event.wait()

    # 优雅关闭
    archive_task.cancel()
    await audit_worker.stop()

    from app.core.redis_client import close_redis
    from app.core.elasticsearch import close_es_client
    await close_redis()
    await close_es_client()

    logger.info("AuditWorker shutdown complete.")


if __name__ == "__main__":
    asyncio.run(main())
