"""Structured observability, OpenTelemetry span hooks, latency analytics, and alert evaluation."""
from __future__ import annotations

import json
import logging
import math
import threading
from collections import Counter, deque
from datetime import datetime, timezone
from typing import Any


try:
    from opentelemetry import trace as otel_trace

    _TRACER = otel_trace.get_tracer("tripsync.bff")
    OTEL_AVAILABLE = True
except Exception:
    _TRACER = None
    OTEL_AVAILABLE = False


class StructuredLogFormatter(logging.Formatter):
    """Formats application logs as single-line JSON for log aggregation."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "request_id"):
            payload["request_id"] = record.request_id
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class ObservabilityStore:
    """Tracks live request latencies, route error rates, AI agent timings, and active alerts."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.total_requests = 0
        self.total_errors = 0
        self.total_4xx = 0
        self.total_duration_s = 0.0
        self._latencies_ms: deque[float] = deque(maxlen=500)
        self._route_counts: Counter[str] = Counter()
        self._route_errors: Counter[str] = Counter()
        self._recent_traces: deque[dict[str, Any]] = deque(maxlen=60)
        self._agent_runs_total = 0
        self._agent_fallbacks_total = 0
        self._alert_history: deque[dict[str, Any]] = deque(maxlen=50)
        self._fx_failures_total = 0
        self._fx_last_failed = False

    def record_fx_lookup(self, *, failed: bool) -> None:
        with self._lock:
            self._fx_last_failed = failed
            if failed:
                self._fx_failures_total += 1

    @property
    def fx_failures_total(self) -> int:
        with self._lock:
            return self._fx_failures_total

    def record_request(
        self,
        *,
        request_id: str,
        method: str,
        path: str,
        status: int,
        duration_s: float,
        cache_status: str = "",
    ) -> None:
        ms = round(duration_s * 1000, 2)
        route_key = f"{method} {path}"
        with self._lock:
            self.total_requests += 1
            self.total_duration_s += duration_s
            self._latencies_ms.append(ms)
            self._route_counts[route_key] += 1
            if status >= 500:
                self.total_errors += 1
                self._route_errors[route_key] += 1
            elif status >= 400:
                self.total_4xx += 1
            if path.startswith("/api/") or path == "/graphql":
                self._recent_traces.appendleft(
                    {
                        "request_id": request_id,
                        "method": method,
                        "path": path,
                        "status": status,
                        "duration_ms": ms,
                        "cache_status": cache_status or "bypass",
                        "at": datetime.now(timezone.utc).isoformat(),
                    }
                )

    def record_agent_run(self, *, used_llm: bool) -> None:
        with self._lock:
            self._agent_runs_total += 1
            if not used_llm:
                self._agent_fallbacks_total += 1

    def _percentile(self, pct: float) -> float:
        with self._lock:
            if not self._latencies_ms:
                return 0.0
            ordered = sorted(self._latencies_ms)
            idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
            return round(ordered[idx], 2)

    def evaluate_alerts(self, *, cache_stats: dict[str, Any], event_stats: dict[str, Any]) -> list[dict[str, Any]]:
        with self._lock:
            error_rate = (self.total_errors / self.total_requests * 100) if self.total_requests else 0.0
            p95 = self._percentile(95)
            total_reqs = self.total_requests
            fx_last_failed = self._fx_last_failed

        alerts: list[dict[str, Any]] = []
        if fx_last_failed:
            alerts.append({
                "id": "TripSyncFXFeedFailure",
                "severity": "warning",
                "status": "firing",
                "value": self.fx_failures_total,
                "threshold": 1,
                "message": "The last provider FX lookup failed; manual receipt rates remain available.",
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
            })
        if self.total_errors >= 5 or (total_reqs >= 20 and error_rate > 5.0):
            alerts.append(
                {
                    "id": "TripSyncHighErrorRate",
                    "severity": "critical",
                    "status": "firing",
                    "value": round(error_rate, 2),
                    "threshold": 5.0,
                    "message": f"5xx error rate is {error_rate:.1f}% ({self.total_errors} errors).",
                    "evaluated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        if p95 > 1200.0:
            alerts.append(
                {
                    "id": "TripSyncHighLatencyP95",
                    "severity": "warning",
                    "status": "firing",
                    "value": p95,
                    "threshold": 1200.0,
                    "message": f"API p95 latency reached {p95} ms (threshold 1200 ms).",
                    "evaluated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        pending_outbox = int(event_stats.get("pending_outbox", 0))
        if pending_outbox > 25:
            alerts.append(
                {
                    "id": "TripSyncOutboxBacklog",
                    "severity": "warning",
                    "status": "firing",
                    "value": pending_outbox,
                    "threshold": 25,
                    "message": f"{pending_outbox} outbox CDC events awaiting dispatch.",
                    "evaluated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        cache_total = int(cache_stats.get("hits", 0)) + int(cache_stats.get("misses", 0))
        if cache_total >= 15 and float(cache_stats.get("hit_rate_pct", 100.0)) < 20.0:
            alerts.append(
                {
                    "id": "TripSyncCacheMissSpike",
                    "severity": "info",
                    "status": "firing",
                    "value": cache_stats.get("hit_rate_pct", 0.0),
                    "threshold": 20.0,
                    "message": f"Cache hit rate dropped to {cache_stats.get('hit_rate_pct', 0.0)}%.",
                    "evaluated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        if not alerts:
            alerts.append(
                {
                    "id": "SystemHealthy",
                    "severity": "ok",
                    "status": "resolved",
                    "value": p95,
                    "threshold": 1200.0,
                    "message": "All SLO thresholds nominal (error rate, p95 latency, CDC outbox, cache).",
                    "evaluated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        with self._lock:
            for alert in alerts:
                if alert["status"] == "firing":
                    self._alert_history.appendleft(alert)
        return alerts

    def summary(
        self,
        *,
        cache_stats: dict[str, Any],
        nosql_stats: dict[str, Any],
        event_stats: dict[str, Any],
    ) -> dict[str, Any]:
        alerts = self.evaluate_alerts(cache_stats=cache_stats, event_stats=event_stats)
        with self._lock:
            avg_ms = round((self.total_duration_s / self.total_requests) * 1000, 2) if self.total_requests else 0.0
            return {
                "otel_enabled": OTEL_AVAILABLE,
                "requests": {
                    "total": self.total_requests,
                    "errors_5xx": self.total_errors,
                    "errors_4xx": self.total_4xx,
                    "avg_ms": avg_ms,
                    "p50_ms": self._percentile(50),
                    "p95_ms": self._percentile(95),
                    "top_routes": [{"route": r, "count": c} for r, c in self._route_counts.most_common(8)],
                },
                "ai_agents": {
                    "runs_total": self._agent_runs_total,
                    "local_fallback_runs": self._agent_fallbacks_total,
                },
                "cache": cache_stats,
                "nosql": nosql_stats,
                "events": event_stats,
                "alerts": alerts,
                "recent_traces": list(self._recent_traces)[:20],
            }


def start_span(name: str):
    """Context manager yielding an OpenTelemetry span when opentelemetry-api is installed."""
    if _TRACER is not None:
        return _TRACER.start_as_current_span(name)

    class _NoopSpan:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    return _NoopSpan()


observability_store = ObservabilityStore()
