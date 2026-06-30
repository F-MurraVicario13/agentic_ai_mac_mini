"""
Tool validation tests — pass with Ollama completely offline.
Tests call tool._run() directly (bypassing the CrewAI agent loop)
and validate Pydantic schemas independently.
"""
import pytest
from pydantic import ValidationError

import services
from guardrails.confirmation import registry, set_session_id
from tools.read_tools import CheckStatusTool, ListTicketsTool, LookupTicketTool, SearchKBTool
from tools.schemas import (
    CheckStatusInput,
    CloseTicketInput,
    CreateTicketInput,
    LookupTicketInput,
    ResetPasswordInput,
    SearchKBInput,
)
from tools.write_tools import CloseTicketTool, CreateTicketTool, ResetPasswordTool


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _setup_session(tmp_path, monkeypatch):
    """Use a temp audit log and a consistent session ID for every test."""
    monkeypatch.setattr("guardrails.audit.audit_logger._path", tmp_path / "test_audit.jsonl")
    set_session_id("test-session")
    registry.clear()
    yield
    registry.clear()


# ---------------------------------------------------------------------------
# Schema validation — READ tools
# ---------------------------------------------------------------------------


class TestLookupTicketInputSchema:
    def test_valid_id(self):
        m = LookupTicketInput(ticket_id="TKT-20260101-AABB01")
        assert m.ticket_id == "TKT-20260101-AABB01"

    @pytest.mark.parametrize(
        "bad_id",
        ["TKT-2026-AABB01", "tkt-20260101-aabb01", "12345", "TKT-20260101-AA", ""],
    )
    def test_invalid_id_raises(self, bad_id):
        with pytest.raises(ValidationError):
            LookupTicketInput(ticket_id=bad_id)


class TestSearchKBInputSchema:
    def test_valid(self):
        m = SearchKBInput(query="vpn connection", max_results=5)
        assert m.max_results == 5

    def test_query_too_short(self):
        with pytest.raises(ValidationError):
            SearchKBInput(query="a")

    def test_max_results_out_of_range(self):
        with pytest.raises(ValidationError):
            SearchKBInput(query="vpn", max_results=20)


class TestResetPasswordInputSchema:
    def test_valid_username(self):
        m = ResetPasswordInput(username="jane.doe")
        assert m.username == "jane.doe"

    def test_username_lowercased(self):
        m = ResetPasswordInput(username="Jane.Doe")
        assert m.username == "jane.doe"

    @pytest.mark.parametrize(
        "bad",
        ["", "Jane Doe", "user name", "user@domain", "123user"],
    )
    def test_invalid_username_raises(self, bad):
        with pytest.raises(ValidationError):
            ResetPasswordInput(username=bad)


class TestCreateTicketInputSchema:
    def test_valid(self):
        m = CreateTicketInput(
            subject="Cannot print",
            description="HP printer on floor 3 is offline since morning.",
            requester="jane.doe",
        )
        assert m.priority.value == "medium"

    def test_subject_too_short(self):
        with pytest.raises(ValidationError):
            CreateTicketInput(subject="Hi", description="x" * 20, requester="jane.doe")

    def test_invalid_priority_raises(self):
        with pytest.raises(ValidationError):
            CreateTicketInput(
                subject="Cannot print",
                description="x" * 20,
                priority="urgent",  # not a valid enum value
                requester="jane.doe",
            )


class TestCloseTicketInputSchema:
    def test_valid(self):
        m = CloseTicketInput(
            ticket_id="TKT-20260101-AABB01",
            resolution="Reinstalled the VPN client. Issue resolved.",
        )
        assert m.ticket_id == "TKT-20260101-AABB01"

    def test_resolution_too_short(self):
        with pytest.raises(ValidationError):
            CloseTicketInput(ticket_id="TKT-20260101-AABB01", resolution="Fixed")


# ---------------------------------------------------------------------------
# Tool _run() — READ tools
# ---------------------------------------------------------------------------


class TestLookupTicketTool:
    def setup_method(self):
        self.tool = LookupTicketTool()

    def test_existing_ticket(self):
        result = self.tool._run(ticket_id="TKT-20260101-AABB01")
        assert "[SUCCESS]" in result
        assert "TKT-20260101-AABB01" in result

    def test_missing_ticket(self):
        result = self.tool._run(ticket_id="TKT-20260101-ZZ9999")
        assert "[ERROR]" in result
        assert "not found" in result.lower()


class TestSearchKBTool:
    def setup_method(self):
        self.tool = SearchKBTool()

    def test_found_articles(self):
        result = self.tool._run(query="vpn connection", max_results=3)
        assert "[SUCCESS]" in result
        assert "VPN" in result or "vpn" in result.lower()

    def test_no_articles_found(self):
        result = self.tool._run(query="zyzyx unknown xyzzy", max_results=3)
        assert "[ERROR]" in result
        assert "No articles found" in result


class TestCheckStatusTool:
    def setup_method(self):
        self.tool = CheckStatusTool()

    def test_known_component_healthy(self):
        result = self.tool._run(component="email")
        assert "[SUCCESS]" in result

    def test_known_component_unhealthy(self):
        result = self.tool._run(component="file_server")
        assert "[SUCCESS]" in result  # successful lookup, status says degraded
        assert "Degraded" in result or "offline" in result

    def test_unknown_component(self):
        result = self.tool._run(component="the_matrix")
        assert "[ERROR]" in result
        assert "Unknown component" in result


# ---------------------------------------------------------------------------
# Tool _run() — WRITE tools (confirmation gate)
# ---------------------------------------------------------------------------


class TestResetPasswordTool:
    def setup_method(self):
        self.tool = ResetPasswordTool()

    def test_valid_user_produces_pending(self):
        result = self.tool._run(username="jane.doe", notify_user=True)
        assert "[PENDING CONFIRMATION]" in result
        assert "jane.doe" in result
        # Must be in registry
        actions = registry.all_pending()
        assert len(actions) == 1
        assert actions[0].payload.tool_name == "reset_password"

    def test_unknown_user_returns_error(self):
        result = self.tool._run(username="no.such.user", notify_user=True)
        assert "[ERROR]" in result
        assert "not found" in result.lower()
        assert len(registry.all_pending()) == 0

    def test_protected_account_denied(self):
        result = self.tool._run(username="admin", notify_user=True)
        assert "[ERROR]" in result
        assert "protected" in result.lower()
        assert len(registry.all_pending()) == 0

    def test_idempotency_same_args_same_key(self):
        self.tool._run(username="jane.doe", notify_user=True)
        key1 = registry.all_pending()[0].payload.idempotency_key
        registry.clear()
        self.tool._run(username="jane.doe", notify_user=True)
        key2 = registry.all_pending()[0].payload.idempotency_key
        assert key1 == key2


class TestCreateTicketTool:
    def setup_method(self):
        self.tool = CreateTicketTool()

    def test_creates_pending_action(self):
        result = self.tool._run(
            subject="Cannot access email",
            description="Outlook fails to connect to Exchange since this morning.",
            priority="high",
            requester="jane.doe",
        )
        assert "[PENDING CONFIRMATION]" in result
        assert len(registry.all_pending()) == 1

    def test_executor_creates_ticket_when_called(self):
        self.tool._run(
            subject="Test ticket subject",
            description="Detailed description of the problem for the test.",
            priority="low",
            requester="bob.smith",
        )
        action = registry.all_pending()[0]
        result = action.executor()
        assert result.ok
        assert result.data is not None


class TestCloseTicketTool:
    def setup_method(self):
        self.tool = CloseTicketTool()

    def test_open_ticket_produces_pending(self):
        result = self.tool._run(
            ticket_id="TKT-20260101-AABB01",
            resolution="Reinstalled Cisco AnyConnect. VPN now connects successfully.",
        )
        assert "[PENDING CONFIRMATION]" in result
        assert len(registry.all_pending()) == 1

    def test_already_closed_ticket_denied(self):
        # First close it
        services.ticketing._tickets["TKT-20260101-AABB01"]["status"] = "closed"
        try:
            result = self.tool._run(
                ticket_id="TKT-20260101-AABB01",
                resolution="Reinstalled Cisco AnyConnect.",
            )
            assert "[ERROR]" in result
            assert "already closed" in result.lower()
        finally:
            services.ticketing._tickets["TKT-20260101-AABB01"]["status"] = "open"

    def test_missing_ticket_returns_error(self):
        result = self.tool._run(
            ticket_id="TKT-20260101-ZZ9999",
            resolution="Some resolution text here.",
        )
        assert "[ERROR]" in result
        assert "not found" in result.lower()
