# Owner: M4 (Safety)
"""FR-06: rule-based safety check on every draft (the last line of defence against prompt injection and hallucination)."""
from __future__ import annotations

from typing import Sequence

from app.domain.models import Evidence, GuardrailResult


class GuardrailChecker:
    """check(draft_text, source_texts, evidence) -> GuardrailResult(passed, violations). Case-insensitive rules:

      refund_promise            refund, cashback, compensation, waive, "credit your account", "reverse the charge"
      time_commitment           "within N hours/days/minutes", by today/tomorrow/tonight, "will be fixed/restored/resolved"
      unsupported_outage_claim  outage / maintenance / "tower down" / "network issue in your area" AND no OUTAGE_BULLETIN in `evidence`
      unsupported_number        any number in the draft (amounts like 299 or 1,180, durations, dates) that does not appear in
                                any of `source_texts` (masked complaint + evidence bodies). Tokens like [PHONE] are ignored.
      pii_leak                  a phone number or email pattern in the draft
      account_action_claim      "we have activated / changed / upgraded / updated your ..."
    passed is True only when there are no violations. Each Violation(rule, match) records the offending text.
    Contract: tests/m4_safety/test_guardrail.py
    """

    def check(self, draft_text: str, source_texts: Sequence[str], evidence: Sequence[Evidence]) -> GuardrailResult:
        raise NotImplementedError("M4: implement GuardrailChecker.check")
