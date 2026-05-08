"""Prometheus 指标定义模块

Phase 6: 监控与可观测性
定义 API Gateway 所有的 Prometheus 指标，供中间件和路由使用。
"""
import logging
from prometheus_client import Counter, Histogram, Gauge, CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST

logger = logging.getLogger(__name__)

# 使用独立注册表，避免与默认注册表冲突
REGISTRY = CollectorRegistry()

# ==================== 请求指标 ====================

gateway_requests_total = Counter(
    "gateway_requests_total",
    "Total number of gateway requests",
    ["method", "path", "status_code", "module"],
    registry=REGISTRY,
)

gateway_request_duration_seconds = Histogram(
    "gateway_request_duration_seconds",
    "Request duration in seconds",
    ["method", "path", "module"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    registry=REGISTRY,
)

# ==================== 限流指标 ====================

rate_limit_rejected_total = Counter(
    "rate_limit_rejected_total",
    "Total number of rate-limited requests",
    ["endpoint", "limit_type"],
    registry=REGISTRY,
)

# ==================== 熔断器指标 ====================

circuit_breaker_state = Gauge(
    "circuit_breaker_state",
    "Circuit breaker state (0=closed, 1=half_open, 2=open)",
    ["endpoint"],
    registry=REGISTRY,
)

circuit_breaker_events_total = Counter(
    "circuit_breaker_events_total",
    "Total number of circuit breaker state change events",
    ["endpoint", "event_type"],
    registry=REGISTRY,
)

# ==================== 路由指标 ====================

routing_upstream_latency = Histogram(
    "routing_upstream_latency",
    "Upstream service response latency in seconds",
    ["service_name", "node_id", "route_id"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0],
    registry=REGISTRY,
)

routing_requests_total = Counter(
    "routing_requests_total",
    "Total number of routing requests",
    ["service_name", "status"],
    registry=REGISTRY,
)

# ==================== 认证指标 ====================

auth_attempts_total = Counter(
    "auth_attempts_total",
    "Total number of authentication attempts",
    ["auth_type", "status"],
    registry=REGISTRY,
)

# ==================== 审计指标 ====================

audit_log_delivered_total = Counter(
    "audit_log_delivered_total",
    "Total number of audit logs delivered to Redis Stream",
    ["module"],
    registry=REGISTRY,
)

audit_log_write_errors_total = Counter(
    "audit_log_write_errors_total",
    "Total number of audit log write errors",
    ["target"],
    registry=REGISTRY,
)


def get_metrics():
    """生成 Prometheus 格式的指标数据"""
    return generate_latest(REGISTRY)


def get_metrics_content_type():
    """返回 Prometheus 指标的 Content-Type"""
    return CONTENT_TYPE_LATEST
