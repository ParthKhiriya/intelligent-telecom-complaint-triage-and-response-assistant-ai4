# Owner: M4 (Safety)
"""FR-06: rule-based safety check on every draft (the last line of defence against prompt injection and hallucination)."""
from __future__ import annotations

import re
from typing import Sequence

from app.domain.enums import KnowledgeType
from app.domain.models import Evidence, GuardrailResult, Violation

_I = re.IGNORECASE
_RULES: tuple[tuple[str, re.Pattern], ...] = (
    ("refund_promise", re.compile(
        r"\b(refund\w*|cash\s?back|compensat\w*|waive[ds]?|credit\w*\s+(?:it\s+)?(?:to\s+)?your\s+account|reverse[ds]?\s+(?:the\s+)?charges?)\b", _I)),
    ("time_commitment", re.compile(
        r"\bwithin\s+(?:\d+|a|an|one|two|three|few|next)\s*\w*\s*(?:hours?|days?|minutes?|mins?|working)\b"
        r"|\bby\s+(?:today|tomorrow|tonight)\b|\btonight\b"
        r"|\bwill\s+be\s+(?:fixed|restored|resolved|sorted|activated)\b"
        r"|\bin\s+\d+\s*(?:hours?|days?|minutes?|mins?)\b", _I)),
    ("account_action_claim", re.compile(
        r"\bwe(?:\s+have|'ve)\s+(?:just\s+)?(?:activated|changed|upgraded|updated|reset|deactivated|blocked|enabled|disabled|switched)\b", _I)),
)
_OUTAGE_WORDS = re.compile(r"\b(outage|maintenance|tower\s+down|network\s+issue\s+in\s+your\s+area)\b", _I)
_PHONE = re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_MASK_TOKEN = re.compile(r"\[[A-Z_]+\]")
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set[str]:
    """Numbers as plain digit strings ('1,180' -> '1180'), ignoring placeholder tokens such as [PHONE]."""
    return {m.group().replace(",", "").rstrip(".") for m in _NUMBER.finditer(_MASK_TOKEN.sub(" ", text))}


class GuardrailChecker:
    """check(draft_text, source_texts, evidence) -> GuardrailResult(passed, violations). Case-insensitive rules:

      refund_promise            refund, cashback, compensation, waive, "credit your account", "reverse the charge"
      time_commitment           "within N hours/days/minutes", by today/tomorrow/tonight, "will be fixed/restored/resolved"
      unsupported_outage_claim  outage / maintenance / "tower down" / "network issue in your area" AND no OUTAGE_BULLETIN in `evidence`
      unsupported_number        a number in the draft that does not appear in any of `source_texts`
      pii_leak                  a phone number or email pattern in the draft
      account_action_claim      "we have activated / changed / upgraded / updated your ..."
    Why rules and not another LLM as judge: they are instant, deterministic, testable and cannot be talked out of
    their decision by the complaint text. Weakness: they only catch what we thought of (paraphrases can slip through).
    Contract: tests/m4_safety/test_guardrail.py
    """

    def check(self, draft_text: str, source_texts: Sequence[str], evidence: Sequence[Evidence]) -> GuardrailResult:
        violations: list[Violation] = []
        for rule, pattern in _RULES:
            violations += [Violation(rule, m.group(0)) for m in pattern.finditer(draft_text)]
        has_bulletin = any(e.type == KnowledgeType.OUTAGE_BULLETIN for e in evidence)
        if not has_bulletin:
            violations += [Violation("unsupported_outage_claim", m.group(0)) for m in _OUTAGE_WORDS.finditer(draft_text)]
        allowed: set[str] = set()
        for source in source_texts:
            allowed |= _numbers(source)
        for number in sorted(_numbers(draft_text) - allowed):
            violations.append(Violation("unsupported_number", number))
        violations += [Violation("pii_leak", m.group(0)) for m in _PHONE.finditer(draft_text)]
        violations += [Violation("pii_leak", m.group(0)) for m in _EMAIL.finditer(draft_text)]
        return GuardrailResult(passed=not violations, violations=violations)
