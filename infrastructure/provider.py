from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from core.models import LLMRequest, LLMResponse, ProviderError
from interfaces.provider import ProviderInterface

CompletionFn = Callable[[LLMRequest], Awaitable[tuple[str, int, int]]]


class GenericAsyncProvider(ProviderInterface):
    def __init__(
        self,
        provider_name: str,
        default_model: str,
        completion_fn: CompletionFn,
        cost_per_1k_input: float = 0.0,
        cost_per_1k_output: float = 0.0,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._name = provider_name
        self._default_model = default_model
        self._completion_fn = completion_fn
        self._cost_per_1k_input = cost_per_1k_input
        self._cost_per_1k_output = cost_per_1k_output
        self._timeout_seconds = timeout_seconds

    @property
    def name(self) -> str:
        return self._name

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model_name = request.model or self._default_model
        started_at = time.perf_counter()
        try:
            content, tokens_in, tokens_out = await asyncio.wait_for(
                self._completion_fn(request),
                timeout=self._timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise ProviderError(
                f"{self._name} sağlayıcısı zaman aşımına uğradı.",
                provider=self._name,
                retryable=True,
            ) from exc
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(
                f"{self._name} çağrısı başarısız: {exc}",
                provider=self._name,
                retryable=True,
            ) from exc

        elapsed_ms = (time.perf_counter() - started_at) * 1000.0
        cost_usd = (
            (tokens_in / 1000.0) * self._cost_per_1k_input
            + (tokens_out / 1000.0) * self._cost_per_1k_output
        )

        return LLMResponse(
            request_id=request.request_id,
            content=content,
            provider=self._name,
            model=model_name,
            cache_hit=False,
            fallback_used=False,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=round(cost_usd, 8),
            latency_ms=round(elapsed_ms, 2),
        )