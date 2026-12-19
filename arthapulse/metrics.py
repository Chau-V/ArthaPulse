"""Prometheus telemetry metrics for ArthaPulse API and worker services."""

from __future__ import annotations

try:
    from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest

    PROMETHEUS_AVAILABLE = True
    REGISTRY = CollectorRegistry()
    HTTP_REQUESTS = Counter(
        "arthapulse_http_requests_total",
        "Total HTTP requests served by ArthaPulse API",
        ["method", "path", "status"],
        registry=REGISTRY,
    )
    HTTP_LATENCY = Histogram(
        "arthapulse_http_request_duration_seconds",
        "HTTP request latency in seconds",
        ["path"],
        buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 15.0, 45.0, 90.0),
        registry=REGISTRY,
    )
    CACHE_EVENTS = Counter(
        "arthapulse_cache_events_total",
        "Cache hit/miss/coalesced/cooldown outcomes",
        ["cache_name", "outcome"],
        registry=REGISTRY,
    )
    SCAN_LATENCY = Histogram(
        "arthapulse_radar_scan_duration_seconds",
        "Radar pipeline inference duration in seconds",
        ["asset_class", "timeframe"],
        buckets=(0.5, 1.0, 2.5, 5.0, 10.0, 20.0, 40.0, 90.0),
        registry=REGISTRY,
    )
    JOBS_ENQUEUED = Counter(
        "arthapulse_jobs_enqueued_total",
        "Background radar jobs enqueued",
        ["asset_class", "universe", "timeframe"],
        registry=REGISTRY,
    )
except ImportError:  # pragma: no cover - fallback if prometheus-client is absent
    PROMETHEUS_AVAILABLE = False
    CONTENT_TYPE_LATEST = "text/plain; version=0.0.4; charset=utf-8"
    REGISTRY = None
    HTTP_REQUESTS = None
    HTTP_LATENCY = None
    CACHE_EVENTS = None
    SCAN_LATENCY = None
    JOBS_ENQUEUED = None


def record_http(method: str, path: str, status: int, duration_sec: float) -> None:
    if not PROMETHEUS_AVAILABLE:
        return
    HTTP_REQUESTS.labels(method=method, path=path, status=str(status)).inc()
    HTTP_LATENCY.labels(path=path).observe(max(0.0, duration_sec))


def record_cache(cache_name: str, outcome: str) -> None:
    if not PROMETHEUS_AVAILABLE:
        return
    CACHE_EVENTS.labels(cache_name=cache_name, outcome=outcome).inc()


def record_scan(asset_class: str, timeframe: str, duration_sec: float) -> None:
    if not PROMETHEUS_AVAILABLE:
        return
    SCAN_LATENCY.labels(asset_class=asset_class, timeframe=timeframe).observe(max(0.0, duration_sec))


def record_job_enqueued(asset_class: str, universe: str, timeframe: str) -> None:
    if not PROMETHEUS_AVAILABLE:
        return
    JOBS_ENQUEUED.labels(asset_class=asset_class, universe=universe, timeframe=timeframe).inc()


def export_metrics() -> tuple[bytes, str]:
    if not PROMETHEUS_AVAILABLE or REGISTRY is None:
        return b"# prometheus_client unavailable\n", CONTENT_TYPE_LATEST
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST
