from __future__ import annotations

import time

from core.models import (
    AllProvidersFailedError,
    GuardrailBlockedError,
    LLMRequest,
    LLMResponse,
    MetricsData,
    ProviderError,
)
from interfaces.cache import CacheInterface
from interfaces.guardrail import GuardrailInterface
from interfaces.metrics import MetricsInterface
from interfaces.router import RouterInterface


class LLMGuardOrchestrator:
    def __init__(
        self,
        guardrail: GuardrailInterface,
        router: RouterInterface,
        cache: CacheInterface | None = None,
        metrics: MetricsInterface | None = None,
        cache_ttl_seconds: int = 3600,
    ) -> None:
        self._guardrail = guardrail
        self._router = router
        self._cache = cache
        self._metrics = metrics
        self._cache_ttl_seconds = cache_ttl_seconds

    async def execute(self, request: LLMRequest) -> LLMResponse:
        started_at = time.perf_counter()
        metric = MetricsData(
            request_id=request.request_id,
            model=request.model,
        )

        input_check = await self._guardrail.check_input(request.prompt)
        if not input_check.allowed:
            metric.blocked = True
            metric.latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
            metric.error = input_check.reason or "Girdi guardrail tarafindan engellendi."
            if self._metrics:
                await self._metrics.record(metric)
            raise GuardrailBlockedError(metric.error, input_check)

        working_request = request.model_copy(update={"prompt": input_check.sanitized_text})
        metric.model = working_request.model

        cache_key: str | None = None
        if self._cache is not None:
            cache_key = self._cache.build_key(working_request)
            cached_response = await self._cache.get(cache_key)
            if cached_response is not None:
                metric.cache_hit = True
                metric.final_provider = cached_response.provider
                metric.model = cached_response.model
                metric.tokens_in = cached_response.tokens_in
                metric.tokens_out = cached_response.tokens_out
                metric.cost_usd = cached_response.cost_usd
                metric.latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
                if self._metrics:
                    await self._metrics.record(metric)
                return cached_response.model_copy(
                    update={"request_id": request.request_id, "cache_hit": True}
                )

        candidates = await self._router.select_providers(working_request)
        last_error: Exception | None = None

        for idx, provider in enumerate(candidates):
            metric.attempted_providers.append(provider.name)
            try:
                response = await provider.generate(working_request)
            except ProviderError as exc:
                last_error = exc
                if not exc.retryable:
                    break
                continue
            except Exception as exc:
                last_error = exc
                continue

            output_check = await self._guardrail.check_output(response.content)
            if not output_check.allowed:
                metric.blocked = True
                metric.final_provider = provider.name
                metric.latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
                metric.error = output_check.reason or "Cikti guardrail tarafindan engellendi."
                if self._metrics:
                    await self._metrics.record(metric)
                raise GuardrailBlockedError(metric.error, output_check)

            final_response = response.model_copy(
                update={
                    "request_id": request.request_id,
                    "content": output_check.sanitized_text,
                    "fallback_used": idx > 0,
                    "cache_hit": False,
                }
            )

            if self._cache is not None and cache_key is not None:
                await self._cache.set(
                    cache_key,
                    final_response,
                    ttl_seconds=self._cache_ttl_seconds,
                )

            metric.final_provider = final_response.provider
            metric.model = final_response.model
            metric.fallback_used = final_response.fallback_used
            metric.tokens_in = final_response.tokens_in
            metric.tokens_out = final_response.tokens_out
            metric.cost_usd = final_response.cost_usd
            metric.latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
            if self._metrics:
                await self._metrics.record(metric)
            return final_response

        metric.latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
        metric.error = str(last_error) if last_error else "Tum saglayicilar basarisiz oldu."
        if self._metrics:
            await self._metrics.record(metric)
        raise AllProvidersFailedError(metric.error) from last_error