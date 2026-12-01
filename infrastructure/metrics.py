from __future__ import annotations

from core.models import MetricsData
from interfaces.metrics import MetricsInterface


class InMemoryMetricsCollector(MetricsInterface):
    def __init__(self) -> None:
        self._records: list[MetricsData] = []

    @property
    def records(self) -> list[MetricsData]:
        return list(self._records)

    async def record(self, data: MetricsData) -> None:
        self._records.append(data.model_copy(deep=True))

    async def summary(self) -> dict[str, float | int]:
        total = len(self._records)
        if total == 0:
            return {
                "total_requests": 0,
                "cache_hits": 0,
                "cache_hit_rate": 0.0,
                "blocked_count": 0,
                "fallback_count": 0,
                "error_count": 0,
                "total_tokens_in": 0,
                "total_tokens_out": 0,
                "total_cost_usd": 0.0,
                "avg_latency_ms": 0.0,
            }

        cache_hits = sum(1 for item in self._records if item.cache_hit)
        blocked_count = sum(1 for item in self._records if item.blocked)
        fallback_count = sum(1 for item in self._records if item.fallback_used)
        error_count = sum(
            1 for item in self._records if not item.blocked and item.error is not None
        )
        total_tokens_in = sum(item.tokens_in for item in self._records)
        total_tokens_out = sum(item.tokens_out for item in self._records)
        total_cost_usd = sum(item.cost_usd for item in self._records)
        avg_latency_ms = sum(item.latency_ms for item in self._records) / total

        return {
            "total_requests": total,
            "cache_hits": cache_hits,
            "cache_hit_rate": round(cache_hits / total, 4),
            "blocked_count": blocked_count,
            "fallback_count": fallback_count,
            "error_count": error_count,
            "total_tokens_in": total_tokens_in,
            "total_tokens_out": total_tokens_out,
            "total_cost_usd": round(total_cost_usd, 8),
            "avg_latency_ms": round(avg_latency_ms, 2),
        }