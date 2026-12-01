from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from core.models import LLMRequest, LLMResponse
from interfaces.cache import CacheInterface


@dataclass
class _CacheEntry:
    response: LLMResponse
    expires_at: datetime


class InMemoryCache(CacheInterface):
    def __init__(self, default_ttl_seconds: int = 3600) -> None:
        self._default_ttl_seconds = default_ttl_seconds
        self._store: dict[str, _CacheEntry] = {}

    def build_key(self, request: LLMRequest) -> str:
        payload = {
            "prompt": request.prompt,
            "system_prompt": request.system_prompt,
            "model": request.model,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        return f"tlg:v1:{digest}"

    async def get(self, key: str) -> LLMResponse | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        now = datetime.now(timezone.utc)
        if now >= entry.expires_at:
            del self._store[key]
            return None
        return entry.response.model_copy(update={"cache_hit": True})

    async def set(self, key: str, response: LLMResponse, ttl_seconds: int | None = None) -> None:
        ttl = self._default_ttl_seconds if ttl_seconds is None else ttl_seconds
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)
        self._store[key] = _CacheEntry(
            response=response.model_copy(update={"cache_hit": False}),
            expires_at=expires_at,
        )