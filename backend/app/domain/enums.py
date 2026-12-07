# Owner: M1 (Platform)  [shared contract: change only by agreement of all members]
"""Closed sets of values used across the whole system. Stored as plain strings in the database."""
from enum import StrEnum


class Category(StrEnum):
    NETWORK = "Network"
    BILLING = "Billing"
    RECHARGE = "Recharge"
    ACTIVATION = "Activation"
    OTHER = "Other"


class Urgency(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Service(StrEnum):
    MOBILE_DATA = "mobile_data"
    VOICE = "voice"
    SMS = "sms"
    BROADBAND = "broadband"
    PREPAID = "prepaid"
    POSTPAID = "postpaid"
    OTHER = "other"


class Channel(StrEnum):
    APP = "app"
    WEB = "web"
    EMAIL = "email"
    CHAT = "chat"
    CALL_NOTE = "call_note"


class LinkType(StrEnum):
    EXACT_DUPLICATE = "exact_duplicate"
    SEMANTIC_DUPLICATE = "semantic_duplicate"
    RELATED_INCIDENT = "related_incident"


class IncidentStatus(StrEnum):
    SUSPECTED = "suspected"  # the system NEVER sets CONFIRMED on its own (no network telemetry)
    CONFIRMED = "confirmed"
    RESOLVED = "resolved"


class ActionCode(StrEnum):
    # Deliberately NO refund / credit / plan-change action (scope boundary of the brief).
    ASK_CLARIFICATION = "ASK_CLARIFICATION"
    ROUTE_TO_AGENT = "ROUTE_TO_AGENT"
    MERGE_WITH_EXISTING = "MERGE_WITH_EXISTING"
    INFORM_KNOWN_OUTAGE = "INFORM_KNOWN_OUTAGE"
    ESCALATE_SUSPECTED_OUTAGE = "ESCALATE_SUSPECTED_OUTAGE"
    GUIDE_TROUBLESHOOTING = "GUIDE_TROUBLESHOOTING"
    VERIFY_RECHARGE_TRANSACTION = "VERIFY_RECHARGE_TRANSACTION"
    EXPLAIN_OR_ESCALATE_BILLING = "EXPLAIN_OR_ESCALATE_BILLING"
    GUIDE_ACTIVATION_STEPS = "GUIDE_ACTIVATION_STEPS"


class FallbackKind(StrEnum):
    CLARIFY = "CLARIFY"  # complaint too vague: ask the customer
    ROUTE_TO_HUMAN = "ROUTE_TO_HUMAN"  # clear but risky / unsupported: a person decides


class CaseStatus(StrEnum):
    TRIAGED = "triaged"
    NEEDS_HUMAN = "needs_human"
    DECIDED = "decided"


class DecisionAction(StrEnum):
    APPROVE = "approve"
    EDIT_APPROVE = "edit_approve"
    ESCALATE = "escalate"
    REQUEST_CLARIFICATION = "request_clarification"
    REJECT_DRAFT = "reject_draft"


class KnowledgeType(StrEnum):
    FAQ = "faq"
    OUTAGE_BULLETIN = "outage_bulletin"
    RESOLVED_COMPLAINT = "resolved_complaint"


class Role(StrEnum):
    AGENT = "agent"
    SUPERVISOR = "supervisor"
