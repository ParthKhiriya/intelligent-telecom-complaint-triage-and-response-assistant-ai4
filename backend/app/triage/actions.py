# Owner: M4 (Safety)
"""FR-05: next-best action from an ordered, declarative rule table (first match wins). See ADR-007."""
from __future__ import annotations

from app.core.config import Settings
from app.domain.models import CaseContext, SuggestedAction


class ActionRecommender:
    """recommend(ctx) -> SuggestedAction. Rule order (first match wins; every rule cites evidence ids):

      1  ctx.policy.fallback == CLARIFY                                   -> ASK_CLARIFICATION            (no evidence ids)
      2  ctx.policy.fallback == ROUTE_TO_HUMAN                            -> ROUTE_TO_AGENT               (none)
      3  a link of type EXACT_DUPLICATE or SEMANTIC_DUPLICATE             -> MERGE_WITH_EXISTING          (the original complaint id)
      4  Network AND an OUTAGE_BULLETIN in ctx.evidence                   -> INFORM_KNOWN_OUTAGE          (that bulletin id)
      5  Network AND ctx.incident is not None AND no bulletin             -> ESCALATE_SUSPECTED_OUTAGE    (incident id)
      6  Network AND a FAQ in evidence                                    -> GUIDE_TROUBLESHOOTING        (that FAQ id)
      7  Recharge AND a FAQ                                               -> VERIFY_RECHARGE_TRANSACTION
      8  Billing AND a FAQ                                                -> EXPLAIN_OR_ESCALATE_BILLING
      9  Activation AND a FAQ                                             -> GUIDE_ACTIVATION_STEPS
      10 otherwise                                                        -> ROUTE_TO_AGENT
    SuggestedAction.text is a short instruction for the AGENT (not the customer), e.g.
    "Inform customer of planned maintenance per BUL-JDH-03. No troubleshooting needed."
    There is deliberately NO refund / credit / plan-change action. Contract: tests/m4_safety/test_actions.py
    """

    def __init__(self, settings: Settings | None = None):
        self.settings = settings

    def recommend(self, ctx: CaseContext) -> SuggestedAction:
        raise NotImplementedError("M4: implement ActionRecommender.recommend")
