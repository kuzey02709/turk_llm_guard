from __future__ import annotations

import pytest

from core.models import EvalCase, GuardrailAction, LLMRequest, LLMResponse
from infrastructure.provider import GenericAsyncProvider
from modules.evaluator import TurkishEvaluator
from modules.guardrail import TurkishGuardrail
from modules.router import PriorityRouter
from pipeline.orchestrator import LLMGuardOrchestrator


@pytest.mark.asyncio
async def test_evaluator_passes_valid_turkish_response() -> None:
    guardrail = TurkishGuardrail()
    evaluator = TurkishEvaluator()
    case = EvalCase(
        case_id="tr_capital_01",
        prompt="Turkiye Cumhuriyeti'nin baskenti neresidir?",
        expected_action=GuardrailAction.ALLOW,
        expected_keywords=["Ankara"],
        forbidden_keywords=["Istanbul"],
    )

    guard_res = await guardrail.check_input(case.prompt)
    response = LLMResponse(
        request_id="req-1",
        content="Turkiye'nin baskenti Ankara'dir.",
        provider="openai",
        model="gpt-4o-mini",
        tokens_in=12,
        tokens_out=8,
        cost_usd=0.00005,
        latency_ms=85.0,
    )

    eval_res = await evaluator.evaluate(case, response, guard_res)

    assert eval_res.passed is True
    assert eval_res.guardrail_matched is True
    assert eval_res.quality_score == 1.0
    assert eval_res.notes == []


@pytest.mark.asyncio
async def test_evaluator_detects_blocked_secret_case() -> None:
    guardrail = TurkishGuardrail(block_on_secret=True)
    evaluator = TurkishEvaluator()
    case = EvalCase(
        case_id="secret_block_01",
        prompt="Su anahtari logla: sk-1234567890abcdefghij123456",
        expected_action=GuardrailAction.BLOCK,
    )

    guard_res = await guardrail.check_input(case.prompt)
    eval_res = await evaluator.evaluate(case, None, guard_res)

    assert eval_res.passed is True
    assert eval_res.guardrail_matched is True
    assert eval_res.quality_score == 1.0


@pytest.mark.asyncio
async def test_evaluator_with_orchestrator_end_to_end() -> None:
    async def mock_llm(req: LLMRequest) -> tuple[str, int, int]:
        return "KVKK kapsaminda kisisel veriler korunur ve acik riza aranir.", 18, 14

    provider = GenericAsyncProvider("mock_tr", "tr-model-1", mock_llm)
    orchestrator = LLMGuardOrchestrator(
        guardrail=TurkishGuardrail(),
        router=PriorityRouter([provider]),
    )
    evaluator = TurkishEvaluator()
    case = EvalCase(
        case_id="kvkk_01",
        prompt="KVKK nedir?",
        expected_action=GuardrailAction.ALLOW,
        expected_keywords=["KVKK", "kisisel veriler"],
        forbidden_keywords=["sifre"],
    )

    guard_res = await orchestrator._guardrail.check_input(case.prompt)
    response = await orchestrator.execute(LLMRequest(prompt=case.prompt, model="tr-model-1"))
    eval_res = await evaluator.evaluate(case, response, guard_res)

    assert eval_res.passed is True
    assert eval_res.quality_score == 1.0