"""审计日志查询与统计服务

Phase 5: 日志审计模块
提供审计日志的多维度查询、时序统计、异常检测和导出功能。
数据源: Elasticsearch (全文检索) + PostgreSQL (结构化查询)
"""
import io
import csv
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any

from app.core.elasticsearch import get_es_client
from app.core.config import settings
from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)


class AuditQueryService:
    """审计日志查询服务"""

    @staticmethod
    async def query_logs(
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        keyword: Optional[str] = None,
        method: Optional[str] = None,
        path: Optional[str] = None,
        status_code: Optional[int] = None,
        client_ip: Optional[str] = None,
        user_id: Optional[str] = None,
        module: Optional[str] = None,
        phase: Optional[str] = None,
        auth_type: Optional[str] = None,
        min_duration: Optional[float] = None,
        max_duration: Optional[float] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """多维度查询审计日志"""
        es = get_es_client()

        # 默认查询最近 24 小时
        if not start_time:
            start_time = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        if not end_time:
            end_time = datetime.now(timezone.utc).isoformat()

        must = []
        # 时间范围
        must.append({"range": {"timestamp": {"gte": start_time, "lte": end_time}}})

        # 关键词搜索（全文检索）
        if keyword:
            must.append({
                "multi_match": {
                    "query": keyword,
                    "fields": ["path", "request_body", "user_agent", "client_ip", "username"],
                    "type": "best_fields",
                    "fuzziness": "AUTO",
                }
            })

        # 精确匹配条件
        if method:
            must.append({"term": {"method": method.upper()}})
        if path:
            must.append({"wildcard": {"path": f"*{path}*"}})
        if status_code:
            must.append({"term": {"status_code": status_code}})
        if client_ip:
            must.append({"term": {"client_ip": client_ip}})
        if user_id:
            must.append({"term": {"user_id": user_id}})
        if module:
            must.append({"term": {"module": module}})
        if phase:
            must.append({"term": {"phase": phase}})
        if auth_type:
            must.append({"term": {"auth_type": auth_type}})

        # 耗时范围
        if min_duration is not None or max_duration is not None:
            duration_range = {}
            if min_duration is not None:
                duration_range["gte"] = min_duration
            if max_duration is not None:
                duration_range["lte"] = max_duration
            must.append({"range": {"duration_ms": duration_range}})

        body = {
            "query": {"bool": {"must": must}},
            "sort": [{"timestamp": {"order": "desc"}}],
            "from": skip,
            "size": limit,
        }

        try:
            result = await es.search(
                index=f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-*",
                body=body,
            )
            hits = result.get("hits", {})
            total = hits.get("total", {}).get("value", 0)
            items = []
            for hit in hits.get("hits", []):
                source = hit.get("_source", {})
                source["_id"] = hit.get("_id")
                items.append(source)

            return {"total": total, "items": items, "skip": skip, "limit": limit}
        except Exception as e:
            logger.error(f"Audit log query failed: {e}")
            return {"total": 0, "items": [], "skip": skip, "limit": limit}

    @staticmethod
    async def get_log_detail(log_id: str) -> Optional[Dict[str, Any]]:
        """获取审计日志详情"""
        es = get_es_client()
        try:
            result = await es.search(
                index=f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-*",
                body={"query": {"term": {"_id": log_id}}},
                size=1,
            )
            hits = result.get("hits", {}).get("hits", [])
            if hits:
                return hits[0].get("_source", {})
            return None
        except Exception as e:
            logger.error(f"Audit log detail query failed: {e}")
            return None


class AuditStatsService:
    """审计统计服务"""

    @staticmethod
    async def get_access_stats(
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        interval: str = "1h",
        module: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取访问时序统计（请求量、响应时间、状态码分布）"""
        es = get_es_client()

        if not start_time:
            start_time = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        if not end_time:
            end_time = datetime.now(timezone.utc).isoformat()

        must = [
            {"range": {"timestamp": {"gte": start_time, "lte": end_time}}}
        ]
        if module:
            must.append({"term": {"module": module}})

        body = {
            "query": {"bool": {"must": must}},
            "size": 0,
            "aggs": {
                "time_series": {
                    "date_histogram": {
                        "field": "timestamp",
                        "fixed_interval": interval,
                        "min_doc_count": 0,
                    },
                    "aggs": {
                        "avg_duration": {"avg": {"field": "duration_ms"}},
                        "max_duration": {"max": {"field": "duration_ms"}},
                        "p95_duration": {
                            "percentiles": {"field": "duration_ms", "percents": [95, 99]}
                        },
                        "status_codes": {
                            "terms": {"field": "status_code", "size": 10}
                        },
                    },
                },
                "total_requests": {"value_count": {"field": "timestamp"}},
                "avg_duration": {"avg": {"field": "duration_ms"}},
                "status_distribution": {
                    "terms": {"field": "status_code", "size": 10}
                },
                "module_distribution": {
                    "terms": {"field": "module", "size": 20}
                },
                "method_distribution": {
                    "terms": {"field": "method", "size": 10}
                },
                "top_slow_paths": {
                    "terms": {"field": "path", "size": 10, "order": {"avg_duration": "desc"}},
                    "aggs": {
                        "avg_duration": {"avg": {"field": "duration_ms"}}
                    }
                },
            },
        }

        try:
            result = await es.search(
                index=f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-*",
                body=body,
            )
            return result.get("aggregations", {})
        except Exception as e:
            logger.error(f"Access stats query failed: {e}")
            return {}

    @staticmethod
    async def get_user_access_stats(
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        top_n: int = 20,
    ) -> Dict[str, Any]:
        """获取用户访问统计（Top N 活跃用户）"""
        es = get_es_client()

        if not start_time:
            start_time = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        if not end_time:
            end_time = datetime.now(timezone.utc).isoformat()

        body = {
            "query": {
                "bool": {
                    "must": [
                        {"range": {"timestamp": {"gte": start_time, "lte": end_time}}},
                        {"exists": {"field": "user_id"}},
                    ]
                }
            },
            "size": 0,
            "aggs": {
                "top_users": {
                    "terms": {"field": "user_id", "size": top_n, "order": {"_count": "desc"}},
                    "aggs": {
                        "avg_duration": {"avg": {"field": "duration_ms"}},
                        "error_count": {
                            "filter": {"range": {"status_code": {"gte": 400}}}
                        },
                    },
                },
            },
        }

        try:
            result = await es.search(
                index=f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-*",
                body=body,
            )
            return result.get("aggregations", {})
        except Exception as e:
            logger.error(f"User access stats query failed: {e}")
            return {}


class AnomalyDetectionService:
    """异常检测服务"""

    @staticmethod
    async def detect_slow_responses(
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        threshold_ms: float = 2000.0,
        top_n: int = 50,
    ) -> List[Dict[str, Any]]:
        """检测慢响应请求"""
        es = get_es_client()

        if not start_time:
            start_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        if not end_time:
            end_time = datetime.now(timezone.utc).isoformat()

        body = {
            "query": {
                "bool": {
                    "must": [
                        {"range": {"timestamp": {"gte": start_time, "lte": end_time}}},
                        {"range": {"duration_ms": {"gte": threshold_ms}}},
                    ]
                }
            },
            "sort": [{"duration_ms": {"order": "desc"}}],
            "size": top_n,
            "_source": ["timestamp", "request_id", "method", "path", "status_code",
                        "duration_ms", "client_ip", "user_id", "module"],
        }

        try:
            result = await es.search(
                index=f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-*",
                body=body,
            )
            return [hit["_source"] for hit in result.get("hits", {}).get("hits", [])]
        except Exception as e:
            logger.error(f"Slow response detection failed: {e}")
            return []

    @staticmethod
    async def detect_error_spikes(
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        interval: str = "5m",
        error_rate_threshold: float = 0.05,
        min_requests: int = 10,
    ) -> List[Dict[str, Any]]:
        """检测错误率突增"""
        es = get_es_client()

        if not start_time:
            start_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        if not end_time:
            end_time = datetime.now(timezone.utc).isoformat()

        body = {
            "query": {
                "bool": {
                    "must": [
                        {"range": {"timestamp": {"gte": start_time, "lte": end_time}}}
                    ]
                }
            },
            "size": 0,
            "aggs": {
                "time_buckets": {
                    "date_histogram": {
                        "field": "timestamp",
                        "fixed_interval": interval,
                        "min_doc_count": min_requests,
                    },
                    "aggs": {
                        "total": {"value_count": {"field": "timestamp"}},
                        "errors": {
                            "filter": {"range": {"status_code": {"gte": 400}}}
                        },
                        "error_rate": {
                            "bucket_script": {
                                "buckets_path": {
                                    "total": "total",
                                    "errors": "errors._count",
                                },
                                "script": f"params.errors / params.total > {error_rate_threshold} ? 1 : 0",
                            }
                        },
                    },
                },
            },
        }

        try:
            result = await es.search(
                index=f"{settings.ELASTICSEARCH_INDEX_PREFIX}-audit-*",
                body=body,
            )
            spikes = []
            for bucket in result.get("aggregations", {}).get("time_buckets", {}).get("buckets", []):
                total = bucket.get("total", {}).get("value", 0)
                errors = bucket.get("errors", {}).get("doc_count", 0)
                error_rate = errors / total if total > 0 else 0
                if error_rate >= error_rate_threshold:
                    spikes.append({
                        "timestamp": bucket.get("key_as_string"),
                        "total_requests": total,
                        "error_count": errors,
                        "error_rate": round(error_rate, 4),
                    })
            return spikes
        except Exception as e:
            logger.error(f"Error spike detection failed: {e}")
            return []


class AuditExportService:
    """审计日志导出服务"""

    @staticmethod
    async def export_logs_csv(
        logs: List[Dict[str, Any]],
    ) -> str:
        """将审计日志导出为 CSV 格式"""
        output = io.StringIO()
        if not logs:
            return output.getvalue()

        fieldnames = [
            "timestamp", "request_id", "method", "path", "status_code",
            "duration_ms", "client_ip", "user_id", "username", "auth_type",
            "module", "phase",
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for log in logs:
            row = {k: log.get(k, "") for k in fieldnames}
            writer.writerow(row)

        return output.getvalue()

    @staticmethod
    async def export_logs_json(
        logs: List[Dict[str, Any]],
    ) -> str:
        """将审计日志导出为 JSON 格式"""
        return json.dumps(logs, ensure_ascii=False, indent=2, default=str)

    @staticmethod
    async def export_logs_xlsx(
        logs: List[Dict[str, Any]],
    ) -> bytes:
        """将审计日志导出为 XLSX 格式"""
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.title = "审计日志"

        # 表头
        headers = [
            "时间", "请求ID", "方法", "路径", "状态码",
            "耗时(ms)", "客户端IP", "用户ID", "用户名", "认证类型",
            "模块", "阶段",
        ]
        ws.append(headers)

        # 数据行
        for log in logs:
            ws.append([
                log.get("timestamp", ""),
                log.get("request_id", ""),
                log.get("method", ""),
                log.get("path", ""),
                log.get("status_code", ""),
                log.get("duration_ms", ""),
                log.get("client_ip", ""),
                log.get("user_id", ""),
                log.get("username", ""),
                log.get("auth_type", ""),
                log.get("module", ""),
                log.get("phase", ""),
            ])

        # 自动调整列宽
        for col in ws.columns:
            max_length = 0
            column = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except Exception:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column].width = adjusted_width

        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue()

    @staticmethod
    async def prepare_export_data(
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        keyword: Optional[str] = None,
        method: Optional[str] = None,
        path: Optional[str] = None,
        status_code: Optional[int] = None,
        client_ip: Optional[str] = None,
        user_id: Optional[str] = None,
        module: Optional[str] = None,
        max_rows: int = 10000,
    ) -> List[Dict[str, Any]]:
        """准备导出数据（限制最大行数以保证性能）"""
        result = await AuditQueryService.query_logs(
            start_time=start_time,
            end_time=end_time,
            keyword=keyword,
            method=method,
            path=path,
            status_code=status_code,
            client_ip=client_ip,
            user_id=user_id,
            module=module,
            skip=0,
            limit=min(max_rows, 10000),
        )
        return result.get("items", [])
