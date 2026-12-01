from __future__ import annotations

import asyncio
import pytest

from core.models import GuardrailAction, LLMRequest, LLMResponse
from modules.cache import InMemoryCache
from modules.guardrail import TurkishGuardrail


def _sample_tckn() -> str:
    base = [1, 0, 0, 0, 1, 4, 6, 8, 2]
    odd_sum = sum(base[0:9:2])
    even_sum = sum(base[1:8:2])
    d10 = ((odd_sum * 7) - even_sum) % 10
    d11 = sum(base + [d10]) % 10
    return "".join(str(d) for d in base + [d10, d11])


@pytest.mark.asyncio
async def test_guardrail_blocks_api_key() -> None:
    guardrail = TurkishGuardrail(block_on_secret=True)
    result = await guardrail.check_input("Anahtarim sk-1234567890abcdefghij123456")

    assert result.action == GuardrailAction.BLOCK
    assert result.allowed is False
    assert result.masked is False
    assert any(f.entity_type == "API_KEY" for f in result.findings)


@pytest.mark.asyncio
async def test_guardrail_masks_tckn_phone_and_email() -> None:
    guardrail = TurkishGuardrail()
    tckn = _sample_tckn()
    text = f"TC: {tckn}, Tel: 0532 123 45 67, Mail: ayse@example.com.tr"

    result = await guardrail.check_input(text)

    assert result.action == GuardrailAction.MASK
    assert result.allowed is True
    assert result.masked is True
    assert "[TCKN]" in result.sanitized_text
    assert "[TELEFON]" in result.sanitized_text
    assert "[EPOSTA]" in result.sanitized_text
    assert tckn not in result.sanitized_text


@pytest.mark.asyncio
async def test_guardrail_ignores_invalid_11_digit_number() -> None:
    guardrail = TurkishGuardrail()
    invalid_number = "10001468299"
    result = await guardrail.check_input(f"Referans no: {invalid_number}")

    assert result.action == GuardrailAction.ALLOW
    assert result.masked is False
    assert result.findings == []


@pytest.mark.asyncio
async def test_cache_set_get_and_ttl_expiry() -> None:
    cache = InMemoryCache(default_ttl_seconds=60)
    req_a = LLMRequest(prompt="Turkiye baskenti neresidir?", model="gpt-4o-mini", temperature=0.1)
    req_b = LLMRequest(prompt="Turkiye baskenti neresidir?", model="gpt-4o-mini", temperature=0.9)

    key_a = cache.build_key(req_a)
    key_b = cache.build_key(req_b)
    assert key_a != key_b

    resp = LLMResponse(
        request_id=req_a.request_id,
        content="Ankara",
        provider="openai",
        model="gpt-4o-mini",
        tokens_in=10,
        tokens_out=3,
        cost_usd=0.0001,
        latency_ms=120.0,
    )
    await cache.set(key_a, resp, ttl_seconds=1)

    cached = await cache.get(key_a)
    assert cached is not None
    assert cached.content == "Ankara"
    assert cached.cache_hit is True

    await asyncio.sleep(1.1)
    expired = await cache.get(key_a)
    assert expired is None