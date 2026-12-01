from __future__ import annotations

import re

from core.models import GuardrailAction, GuardrailResult, PIIFinding
from interfaces.guardrail import GuardrailInterface


class TurkishGuardrail(GuardrailInterface):
    def __init__(self, block_on_secret: bool = True) -> None:
        self._block_on_secret = block_on_secret
        self._secret_patterns: list[re.Pattern[str]] = [
            re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
            re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
            re.compile(r"(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}['\"]?"),
        ]
        self._tckn_pattern = re.compile(r"\b[1-9][0-9]{10}\b")
        self._phone_pattern = re.compile(
            r"(?<!\d)(?:\+90|0)?\s*\(?5[0-9]{2}\)?[\s.-]?[0-9]{3}[\s.-]?[0-9]{2}[\s.-]?[0-9]{2}(?!\d)"
        )
        self._email_pattern = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

    @staticmethod
    def is_valid_tckn(value: str) -> bool:
        if not re.fullmatch(r"[1-9][0-9]{10}", value):
            return False
        digits = [int(ch) for ch in value]
        odd_sum = sum(digits[0:9:2])
        even_sum = sum(digits[1:8:2])
        tenth_digit = ((odd_sum * 7) - even_sum) % 10
        if digits[9] != tenth_digit:
            return False
        eleventh_digit = sum(digits[0:10]) % 10
        return digits[10] == eleventh_digit

    async def check_input(self, text: str) -> GuardrailResult:
        return self._inspect(text)

    async def check_output(self, text: str) -> GuardrailResult:
        return self._inspect(text)

    def _inspect(self, text: str) -> GuardrailResult:
        findings: list[PIIFinding] = []
        working_text = text

        secret_count = 0
        for pattern in self._secret_patterns:
            matches = pattern.findall(working_text)
            if matches:
                secret_count += len(matches)
                working_text = pattern.sub("[API_KEY]", working_text)

        if secret_count > 0:
            findings.append(
                PIIFinding(
                    entity_type="API_KEY",
                    count=secret_count,
                    masked_token="[API_KEY]",
                )
            )
            if self._block_on_secret:
                return GuardrailResult(
                    action=GuardrailAction.BLOCK,
                    allowed=False,
                    masked=False,
                    sanitized_text=text,
                    findings=findings,
                    reason="Gizli API anahtari veya token tespit edildi.",
                )

        valid_tckns = [
            match.group(0)
            for match in self._tckn_pattern.finditer(working_text)
            if self.is_valid_tckn(match.group(0))
        ]
        if valid_tckns:
            for tckn in set(valid_tckns):
                working_text = re.sub(rf"\b{re.escape(tckn)}\b", "[TCKN]", working_text)
            findings.append(
                PIIFinding(
                    entity_type="TCKN",
                    count=len(valid_tckns),
                    masked_token="[TCKN]",
                )
            )

        phone_matches = self._phone_pattern.findall(working_text)
        if phone_matches:
            working_text = self._phone_pattern.sub("[TELEFON]", working_text)
            findings.append(
                PIIFinding(
                    entity_type="PHONE",
                    count=len(phone_matches),
                    masked_token="[TELEFON]",
                )
            )

        email_matches = self._email_pattern.findall(working_text)
        if email_matches:
            working_text = self._email_pattern.sub("[EPOSTA]", working_text)
            findings.append(
                PIIFinding(
                    entity_type="EMAIL",
                    count=len(email_matches),
                    masked_token="[EPOSTA]",
                )
            )

        if findings:
            return GuardrailResult(
                action=GuardrailAction.MASK,
                allowed=True,
                masked=True,
                sanitized_text=working_text,
                findings=findings,
            )

        return GuardrailResult(
            action=GuardrailAction.ALLOW,
            allowed=True,
            masked=False,
            sanitized_text=text,
            findings=[],
        )