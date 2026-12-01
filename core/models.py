from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class GuardrailAction(str, Enum):
    ALLOW = "allow"
    MASK = "mask"
    BLOCK = "block"


class PIIFinding(BaseModel):
    entity_type: str
    count: int = Field(ge=1)
    masked_token: str


class GuardrailResult(BaseModel):
    action: GuardrailAction = GuardrailAction.ALLOW
    allowed: bool = True
    masked: bool = False
    sanitized_text: str
    findings: list[PIIFinding] = Field(default_factory=list)
    reason: str | None = None


class LLMRequest(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    prompt: str
    system_prompt: str | None = None
    model: str | None = None
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, gt=0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    request_id: str
    content: str
    provider: str
    model: str
    cache_hit: bool = False
    fallback_used: bool = False
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0.0)
    latency_ms: float = Field(default=0.0, ge=0.0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MetricsData(BaseModel):
    request_id: str
    attempted_providers: list[str] = Field(default_factory=list)
    final_provider: str | None = None
    model: str | None = None
    blocked: bool = False
    cache_hit: bool = False
    fallback_used: bool = False
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0.0)
    latency_ms: float = Field(default=0.0, ge=0.0)
    error: str | None = None


class EvalCase(BaseModel):
    case_id: str
    prompt: str
    expected_action: GuardrailAction = GuardrailAction.ALLOW
    expected_keywords: list[str] = Field(default_factory=list)
    forbidden_keywords: list[str] = Field(default_factory=list)


class EvalResult(BaseModel):
    case_id: str
    passed: bool
    guardrail_matched: bool
    quality_score: float = Field(default=1.0, ge=0.0, le=1.0)
    notes: list[str] = Field(default_factory=list)


class TurkGuardError(Exception):
    pass


class GuardrailBlockedError(TurkGuardError):
    def __init__(self, message: str, result: GuardrailResult) -> None:
        super().__init__(message)
        self.result = result


class ProviderError(TurkGuardError):
    def __init__(self, message: str, provider: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable


class AllProvidersFailedError(TurkGuardError):
    pass