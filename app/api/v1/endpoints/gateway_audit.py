"""网关管理接口 - 审计日志查询/统计/导出/异常检测

Phase 5: 日志审计模块
提供多维度审计日志查询、时序统计、异常检测和日志导出功能。
"""
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user, require_permission
from app.models.user import User
from app.schemas.gateway import (
    AuditLogQueryParams,
    AuditLogResponse,
    AuditStatsResponse,
    AnomalySlowResponse,
    AnomalyErrorSpike,
    AuditExportRequest,
)
from app.services.audit_service import (
    AuditQueryService,
    AuditStatsService,
    AnomalyDetectionService,
    AuditExportService,
)

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(require_permission("gateway:admin"))])


# ==================== 审计日志查询 ====================

@router.get("/audit/logs", summary="查询审计日志")
async def query_audit_logs(
    start_time: Optional[str] = Query(None, description="开始时间 (ISO 8601)"),
    end_time: Optional[str] = Query(None, description="结束时间 (ISO 8601)"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    method: Optional[str] = Query(None, description="HTTP 方法"),
    path: Optional[str] = Query(None, description="请求路径(支持模糊匹配)"),
    status_code: Optional[int] = Query(None, description="状态码"),
    client_ip: Optional[str] = Query(None, description="客户端 IP"),
    user_id: Optional[str] = Query(None, description="用户 ID"),
    module: Optional[str] = Query(None, description="模块: auth/rate_limit/circuit_breaker/routing/gateway/api"),
    phase: Optional[str] = Query(None, description="阶段"),
    auth_type: Optional[str] = Query(None, description="认证类型"),
    min_duration: Optional[float] = Query(None, description="最小耗时(ms)"),
    max_duration: Optional[float] = Query(None, description="最大耗时(ms)"),
    skip: int = Query(0, ge=0, description="偏移量"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    current_user: User = Depends(get_current_active_user),
):
    """多维度查询审计日志（支持全文检索 + 结构化过滤 + 分页）"""
    return await AuditQueryService.query_logs(
        start_time=start_time,
        end_time=end_time,
        keyword=keyword,
        method=method,
        path=path,
        status_code=status_code,
        client_ip=client_ip,
        user_id=user_id,
        module=module,
        phase=phase,
        auth_type=auth_type,
        min_duration=min_duration,
        max_duration=max_duration,
        skip=skip,
        limit=limit,
    )


@router.get("/audit/logs/{log_id}", summary="获取审计日志详情")
async def get_audit_log_detail(
    log_id: str,
    current_user: User = Depends(get_current_active_user),
):
    """获取单条审计日志的完整详情"""
    result = await AuditQueryService.get_log_detail(log_id)
    if not result:
        raise HTTPException(status_code=404, detail="Audit log not found")
    return result


# ==================== 访问统计 ====================

@router.get("/audit/stats/access", summary="访问时序统计")
async def get_access_stats(
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    interval: str = Query("1h", description="时间间隔: 1m/5m/15m/30m/1h/6h/1d"),
    module: Optional[str] = Query(None, description="模块过滤"),
    current_user: User = Depends(get_current_active_user),
):
    """获取访问时序统计（请求量、响应时间、状态码分布、Top 慢路径）"""
    return await AuditStatsService.get_access_stats(
        start_time=start_time,
        end_time=end_time,
        interval=interval,
        module=module,
    )


@router.get("/audit/stats/users", summary="用户访问统计")
async def get_user_access_stats(
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    top_n: int = Query(20, ge=1, le=100, description="Top N 用户数"),
    current_user: User = Depends(get_current_active_user),
):
    """获取用户访问统计（Top N 活跃用户）"""
    return await AuditStatsService.get_user_access_stats(
        start_time=start_time,
        end_time=end_time,
        top_n=top_n,
    )


# ==================== 异常检测 ====================

@router.get("/audit/anomalies", summary="审计日志异常检测汇总（P1-9）")
async def get_audit_anomalies(
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    current_user: User = Depends(get_current_active_user),
):
    """获取审计日志异常检测汇总（慢响应 + 错误率突增）"""
    slow_responses = await AnomalyDetectionService.detect_slow_responses(
        start_time=start_time,
        end_time=end_time,
        threshold_ms=2000.0,
        top_n=20,
    )
    error_spikes = await AnomalyDetectionService.detect_error_spikes(
        start_time=start_time,
        end_time=end_time,
        interval="5m",
        error_rate_threshold=0.05,
        min_requests=10,
    )
    return {
        "slow_responses": slow_responses,
        "error_spikes": error_spikes,
    }


@router.get("/audit/anomaly/slow-responses", summary="慢响应检测")
async def detect_slow_responses(
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    threshold_ms: float = Query(2000.0, description="慢响应阈值(ms)"),
    top_n: int = Query(50, ge=1, le=200, description="返回数量"),
    current_user: User = Depends(get_current_active_user),
):
    """检测慢响应请求（超过阈值的请求列表）"""
    return await AnomalyDetectionService.detect_slow_responses(
        start_time=start_time,
        end_time=end_time,
        threshold_ms=threshold_ms,
        top_n=top_n,
    )


@router.get("/audit/anomaly/error-spikes", summary="错误率突增检测")
async def detect_error_spikes(
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    interval: str = Query("5m", description="检测间隔"),
    error_rate_threshold: float = Query(0.05, description="错误率阈值"),
    min_requests: int = Query(10, description="最小请求数"),
    current_user: User = Depends(get_current_active_user),
):
    """检测错误率突增的时间段"""
    return await AnomalyDetectionService.detect_error_spikes(
        start_time=start_time,
        end_time=end_time,
        interval=interval,
        error_rate_threshold=error_rate_threshold,
        min_requests=min_requests,
    )


# ==================== 日志导出 ====================

@router.get("/audit/export", summary="导出审计日志")
async def export_audit_logs(
    format: str = Query("csv", description="导出格式: csv/json/xlsx"),
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    method: Optional[str] = Query(None, description="HTTP 方法"),
    path: Optional[str] = Query(None, description="请求路径"),
    status_code: Optional[int] = Query(None, description="状态码"),
    client_ip: Optional[str] = Query(None, description="客户端 IP"),
    user_id: Optional[str] = Query(None, description="用户 ID"),
    module: Optional[str] = Query(None, description="模块"),
    current_user: User = Depends(get_current_active_user),
):
    """导出审计日志（支持 CSV/JSON/XLSX 格式）"""
    # 准备数据
    logs = await AuditExportService.prepare_export_data(
        start_time=start_time,
        end_time=end_time,
        keyword=keyword,
        method=method,
        path=path,
        status_code=status_code,
        client_ip=client_ip,
        user_id=user_id,
        module=module,
    )

    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

    if format == "json":
        content = await AuditExportService.export_logs_json(logs)
        return Response(
            content=content,
            media_type="application/json",
            headers={
                "Content-Disposition": f"attachment; filename=audit_logs_{timestamp_str}.json"
            },
        )
    elif format == "xlsx":
        content = await AuditExportService.export_logs_xlsx(logs)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename=audit_logs_{timestamp_str}.xlsx"
            },
        )
    else:  # csv
        content = await AuditExportService.export_logs_csv(logs)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8-sig",
            headers={
                "Content-Disposition": f"attachment; filename=audit_logs_{timestamp_str}.csv"
            },
        )
