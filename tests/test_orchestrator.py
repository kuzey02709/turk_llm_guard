from __future__ import annotations

import pytest

from core.models import AllProvidersFailedError, GuardrailBlockedError, LLMRequest, ProviderError
from infrastructure.metrics import InMemoryMetricsCollector
from infrastructure.provider import GenericAsyncProvider
from modules.cache import InMemoryCache
from modules.guardrail import TurkishGuardrail
from modules.router import PriorityRouter
from pipeline.orchestrator import LLMGuardOrchestrator


def _sample_tckn() -> str:
    base = [1, 0, 0, 0, 1, 4, 6, 8, 2]
    odd_sum = sum(base[0:9:2])
    even_sum = sum(base[1:8:2])
    d10 = ((odd_sum * 7) - even_sum) % 10
    d11 = sum(base + [d10]) % 10
    return "".join(str(d) for d in base + [d10, d11])


@pytest.mark.asyncio
async def test_orchestrator_fallback_cache_and_metrics() -> None:
    calls: dict[str, int] = {"primary": 0, "backup": 0}

    async def primary_fn(req: LLMRequest) -> tuple[str, int, int]:
        calls["primary"] += 1
        raise ProviderError("Primary down", provider="primary", retryable=True)

    async def backup_fn(req: LLMRequest) -> tuple[str, int, int]:
        calls["backup"] += 1
        return f"Yanit: {req.prompt}", 20, 10

    primary = GenericAsyncProvider("primary", "model-a", primary_fn, 0.001, 0.002)
    backup = GenericAsyncProvider("backup", "model-b", backup_fn, 0.001, 0.002)

    guardrail = TurkishGuardrail()
    cache = InMemoryCache()
    router = PriorityRouter([primary, backup], model_to_provider={"model-a": "primary"})
    metrics = InMemoryMetricsCollector()
    orchestrator = LLMGuardOrchestrator(
        guardrail=guardrail,
        router=router,
        cache=cache,
        metrics=metrics,
    )

    tckn = _sample_tckn()
    req1 = LLMRequest(prompt=f"TC {tckn} icin ozet ver", model="model-a")
    res1 = await orchestrator.execute(req1)

    assert res1.fallback_used is True
    assert res1.provider == "backup"
    assert "[TCKN]" in res1.content
    assert tckn not in res1.content
    assert calls["backup"] == 1

    req2 = LLMRequest(prompt=f"TC {tckn} icin ozet ver", model="model-a")
    res2 = await orchestrator.execute(req2)

    assert res2.cache_hit is True
    assert calls["backup"] == 1

    summary = await metrics.summary()
    assert summary["total_requests"] == 2
    assert summary["cache_hits"] == 1
    assert summary["fallback_count"] == 1


@pytest.mark.asyncio
async def test_orchestrator_blocks_secret_and_raises_all_failed() -> None:
    async def failing_fn(req: LLMRequest) -> tuple[str, int, int]:
        raise ProviderError("Timeout", provider="only", retryable=True)

    only = GenericAsyncProvider("only", "model-x", failing_fn)
    metrics = InMemoryMetricsCollector()
    orchestrator = LLMGuardOrchestrator(
        guardrail=TurkishGuardrail(),
        router=PriorityRouter([only]),
        metrics=metrics,
    )

    with pytest.raises(GuardrailBlockedError):
        await orchestrator.execute(LLMRequest(prompt="Token: sk-1234567890abcdefghij123456"))

    with pytest.raises(AllProvidersFailedError):
        await orchestrator.execute(LLMRequest(prompt="Normal bir soru"))

    summary = await metrics.summary()
    assert summary["blocked_count"] == 1
    assert summary["error_count"] == 1