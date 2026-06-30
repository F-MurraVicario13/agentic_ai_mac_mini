import uuid
from datetime import datetime, timezone
from enum import Enum


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


_VALID_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    TicketStatus.OPEN: {TicketStatus.IN_PROGRESS, TicketStatus.CLOSED},
    TicketStatus.IN_PROGRESS: {TicketStatus.RESOLVED, TicketStatus.CLOSED},
    TicketStatus.RESOLVED: {TicketStatus.CLOSED, TicketStatus.OPEN},
    TicketStatus.CLOSED: set(),
}

_CRITICAL_KEYWORDS = {"outage", "down", "critical", "production", "emergency", "breach"}
_HIGH_KEYWORDS = {"slow", "degraded", "intermittent", "multiple users", "team blocked"}
_MEDIUM_KEYWORDS = {"error", "fail", "broken", "not working", "unable", "cannot"}


def generate_ticket_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d")
    uid = uuid.uuid4().hex[:6].upper()
    return f"TKT-{ts}-{uid}"


def is_valid_transition(current: TicketStatus, target: TicketStatus) -> bool:
    return target in _VALID_TRANSITIONS.get(current, set())


def calculate_priority(keywords: list[str]) -> TicketPriority:
    """Pure: classify priority from extracted keywords. No LLM, no network."""
    text = " ".join(k.lower() for k in keywords)
    if any(w in text for w in _CRITICAL_KEYWORDS):
        return TicketPriority.CRITICAL
    if any(w in text for w in _HIGH_KEYWORDS):
        return TicketPriority.HIGH
    if any(w in text for w in _MEDIUM_KEYWORDS):
        return TicketPriority.MEDIUM
    return TicketPriority.LOW
