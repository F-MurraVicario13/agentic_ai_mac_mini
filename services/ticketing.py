from datetime import datetime, timezone

from .base import TicketingService
from core.ticket import generate_ticket_id, TicketStatus


_SEED_TICKETS = [
    {
        "id": "TKT-20260101-AABB01",
        "status": "open",
        "priority": "high",
        "subject": "Cannot access VPN from home office",
        "description": "VPN client fails to connect after Windows update.",
        "requester": "jane.doe",
        "assignee": None,
        "created_at": "2026-06-28T09:00:00Z",
        "updated_at": "2026-06-28T09:00:00Z",
    },
    {
        "id": "TKT-20260102-BBCC02",
        "status": "in_progress",
        "priority": "critical",
        "subject": "Email server not delivering messages",
        "description": "All outbound email stuck in queue since 08:00.",
        "requester": "bob.smith",
        "assignee": "helpdesk-tier2",
        "created_at": "2026-06-29T08:05:00Z",
        "updated_at": "2026-06-29T10:22:00Z",
    },
    {
        "id": "TKT-20260630-CCDD03",
        "status": "resolved",
        "priority": "medium",
        "subject": "Printer offline in Building B",
        "description": "HP LaserJet on floor 3 shows offline in print queue.",
        "requester": "alice.jones",
        "assignee": "helpdesk-tier1",
        "created_at": "2026-06-30T07:30:00Z",
        "updated_at": "2026-06-30T11:00:00Z",
    },
]


class FakeTicketingService(TicketingService):
    """In-memory ticketing store. Persists only for process lifetime."""

    def __init__(self) -> None:
        self._tickets: dict[str, dict] = {t["id"]: dict(t) for t in _SEED_TICKETS}

    def get_ticket(self, ticket_id: str) -> dict | None:
        return dict(self._tickets[ticket_id]) if ticket_id in self._tickets else None

    def create_ticket(
        self,
        subject: str,
        description: str,
        priority: str,
        requester: str,
    ) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        ticket = {
            "id": generate_ticket_id(),
            "status": TicketStatus.OPEN.value,
            "priority": priority,
            "subject": subject,
            "description": description,
            "requester": requester,
            "assignee": None,
            "created_at": now,
            "updated_at": now,
        }
        self._tickets[ticket["id"]] = ticket
        return dict(ticket)

    def close_ticket(self, ticket_id: str, resolution: str) -> dict:
        if ticket_id not in self._tickets:
            raise KeyError(f"Ticket {ticket_id} not found")
        now = datetime.now(timezone.utc).isoformat()
        self._tickets[ticket_id]["status"] = TicketStatus.CLOSED.value
        self._tickets[ticket_id]["resolution"] = resolution
        self._tickets[ticket_id]["updated_at"] = now
        return dict(self._tickets[ticket_id])

    def list_tickets(self, requester: str | None = None) -> list[dict]:
        tickets = list(self._tickets.values())
        if requester:
            tickets = [t for t in tickets if t.get("requester") == requester]
        return [dict(t) for t in tickets]
