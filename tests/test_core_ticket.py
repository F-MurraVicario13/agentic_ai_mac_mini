import re

import pytest

from core.ticket import (
    TicketPriority,
    TicketStatus,
    calculate_priority,
    generate_ticket_id,
    is_valid_transition,
)


class TestGenerateTicketId:
    def test_format(self):
        tid = generate_ticket_id()
        assert re.match(r"^TKT-\d{8}-[A-Z0-9]{6}$", tid), f"Bad format: {tid}"

    def test_uniqueness(self):
        ids = {generate_ticket_id() for _ in range(50)}
        assert len(ids) == 50


class TestIsValidTransition:
    @pytest.mark.parametrize(
        "current,target,expected",
        [
            (TicketStatus.OPEN, TicketStatus.IN_PROGRESS, True),
            (TicketStatus.OPEN, TicketStatus.CLOSED, True),
            (TicketStatus.OPEN, TicketStatus.RESOLVED, False),
            (TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED, True),
            (TicketStatus.IN_PROGRESS, TicketStatus.CLOSED, True),
            (TicketStatus.IN_PROGRESS, TicketStatus.OPEN, False),
            (TicketStatus.RESOLVED, TicketStatus.CLOSED, True),
            (TicketStatus.RESOLVED, TicketStatus.OPEN, True),
            (TicketStatus.RESOLVED, TicketStatus.IN_PROGRESS, False),
            (TicketStatus.CLOSED, TicketStatus.OPEN, False),
            (TicketStatus.CLOSED, TicketStatus.IN_PROGRESS, False),
        ],
    )
    def test_transition(self, current, target, expected):
        assert is_valid_transition(current, target) == expected


class TestCalculatePriority:
    @pytest.mark.parametrize(
        "keywords,expected",
        [
            (["production", "outage"], TicketPriority.CRITICAL),
            (["system", "down"], TicketPriority.CRITICAL),
            (["multiple users", "affected"], TicketPriority.HIGH),
            (["slow", "response"], TicketPriority.HIGH),
            (["error", "login"], TicketPriority.MEDIUM),
            (["not working"], TicketPriority.MEDIUM),
            (["question", "about", "software"], TicketPriority.LOW),
            ([], TicketPriority.LOW),
        ],
    )
    def test_priority(self, keywords, expected):
        assert calculate_priority(keywords) == expected
