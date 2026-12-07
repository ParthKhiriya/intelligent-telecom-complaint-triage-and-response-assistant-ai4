# Owner: M4 (Safety)
"""FR-05: next-best action from an ordered, declarative rule table (first match wins). See ADR-007."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from app.core.config import Settings
from app.domain.enums import ActionCode, Category, FallbackKind, KnowledgeType, LinkType
from app.domain.models import CaseContext, SuggestedAction


def _first(ctx: CaseContext, kind: KnowledgeType):
    return next((e for e in ctx.evidence if e.type == kind), None)


def _duplicate_link(ctx: CaseContext):
    return next((l for l in ctx.links if l.link_type in (LinkType.EXACT_DUPLICATE, LinkType.SEMANTIC_DUPLICATE)), None)


@dataclass(frozen=True)
class Rule:
    """One row of the table: a name (for logs), a test, and how to build the action once the test matched."""
    name: str
    matches: Callable[[CaseContext], bool]
    build: Callable[[CaseContext], SuggestedAction]


def _faq_rule(name: str, category: Category, code: ActionCode, text: str) -> Rule:
    return Rule(name, lambda c: c.classification.category == category and _first(c, KnowledgeType.FAQ) is not None,
                lambda c: SuggestedAction(code, text.format(id=_first(c, KnowledgeType.FAQ).id),
                                          [_first(c, KnowledgeType.FAQ).id]))


# ORDER IS THE POLICY: earlier rows win. To change behaviour, move or edit a row; no other code changes.
RULES: tuple[Rule, ...] = (
    Rule("clarify", lambda c: c.policy.fallback == FallbackKind.CLARIFY,
         lambda c: SuggestedAction(ActionCode.ASK_CLARIFICATION,
                                   "Ask the customer which service is affected, since when, and where. The complaint is too vague to act on.")),
    Rule("route_human", lambda c: c.policy.fallback == FallbackKind.ROUTE_TO_HUMAN,
         lambda c: SuggestedAction(ActionCode.ROUTE_TO_AGENT,
                                   "Handle manually: the system is not confident enough to suggest a specific action.")),
    Rule("merge_duplicate", lambda c: _duplicate_link(c) is not None,
         lambda c: SuggestedAction(ActionCode.MERGE_WITH_EXISTING,
                                   f"Likely the same issue as complaint {_duplicate_link(c).related_complaint_id}: merge and reply once.",
                                   [_duplicate_link(c).related_complaint_id])),
    Rule("known_outage",
         lambda c: c.classification.category == Category.NETWORK and _first(c, KnowledgeType.OUTAGE_BULLETIN) is not None,
         lambda c: SuggestedAction(
             ActionCode.INFORM_KNOWN_OUTAGE,
             f"Inform customer of the known issue per {_first(c, KnowledgeType.OUTAGE_BULLETIN).id}. No troubleshooting needed.",
             [_first(c, KnowledgeType.OUTAGE_BULLETIN).id])),
    Rule("suspected_outage", lambda c: c.classification.category == Category.NETWORK and c.incident is not None,
         lambda c: SuggestedAction(
             ActionCode.ESCALATE_SUSPECTED_OUTAGE,
             f"Several customers in this area report the same problem (incident {c.incident.id}). Escalate to the network team; do not state that an outage is confirmed.",
             [c.incident.id])),
    _faq_rule("network_faq", Category.NETWORK, ActionCode.GUIDE_TROUBLESHOOTING,
              "Walk the customer through the troubleshooting steps in {id}."),
    _faq_rule("recharge_faq", Category.RECHARGE, ActionCode.VERIFY_RECHARGE_TRANSACTION,
              "Verify the transaction status in the recharge system as described in {id}. Do not promise a refund or an activation time."),
    _faq_rule("billing_faq", Category.BILLING, ActionCode.EXPLAIN_OR_ESCALATE_BILLING,
              "Explain the charge using {id}, or escalate to billing if it cannot be explained."),
    _faq_rule("activation_faq", Category.ACTIVATION, ActionCode.GUIDE_ACTIVATION_STEPS,
              "Check the activation status and guide the customer using {id}."),
)

_FALLBACK = SuggestedAction(ActionCode.ROUTE_TO_AGENT, "No approved guidance matches this case: handle manually.")


class ActionRecommender:
    """recommend(ctx) -> SuggestedAction using the ordered RULES table above (first match wins; every rule cites
    its evidence ids). There is deliberately NO refund / credit / plan-change action: the brief forbids the system
    from deciding money matters. Contract: tests/m4_safety/test_actions.py"""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings

    def recommend(self, ctx: CaseContext) -> SuggestedAction:
        for rule in RULES:
            if rule.matches(ctx):
                return rule.build(ctx)
        return _FALLBACK
