"""
Error-handling contract tests — tools must NEVER crash or expose raw tracebacks.
Every failure mode returns a [ERROR] string with a user-facing message.
"""
from unittest.mock import patch

import pytest

from guardrails.confirmation import execute_confirmed, registry, set_session_id
from tools.read_tools import CheckStatusTool, LookupTicketTool, SearchKBTool
from tools.write_tools import CloseTicketTool, ResetPasswordTool


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr("guardrails.audit.audit_logger._path", tmp_path / "test_audit.jsonl")
    set_session_id("err-session")
    registry.clear()
    yield
    registry.clear()


class TestServiceExceptionsAreContained:
    """If a service raises unexpectedly, the tool must catch and return [ERROR]."""

    def test_lookup_ticket_service_crash(self):
        tool = LookupTicketTool()
        with patch("services.ticketing.get_ticket", side_effect=RuntimeError("DB is on fire")):
            result = tool._run(ticket_id="TKT-20260101-AABB01")
        assert "[ERROR]" in result
        assert "DB is on fire" in result or "Service error" in result
        assert "Traceback" not in result

    def test_search_kb_service_crash(self):
        tool = SearchKBTool()
        with patch("services.knowledge_base.search", side_effect=ConnectionError("timeout")):
            result = tool._run(query="vpn setup")
        assert "[ERROR]" in result
        assert "Traceback" not in result

    def test_check_status_service_crash(self):
        tool = CheckStatusTool()
        with patch(
            "services.system_status.get_component_status", side_effect=Exception("network error")
        ):
            result = tool._run(component="email")
        assert "[ERROR]" in result
        assert "Traceback" not in result


class TestWriteToolExecutorFailureContained:
    """If the executor closure (Phase 2) fails, execute_confirmed returns a clean ToolResult."""

    def test_executor_exception_contained(self):
        tool = ResetPasswordTool()
        tool._run(username="jane.doe", notify_user=False)

        action = registry.all_pending()[0]
        idem_key = action.payload.idempotency_key

        # Patch the identity service so the executor explodes
        with patch("services.identity.reset_password", side_effect=RuntimeError("auth store down")):
            result = execute_confirmed(idem_key)

        assert not result.ok
        assert result.error is not None
        assert "Traceback" not in (result.error or "")

    def test_double_confirm_is_safe(self):
        """Confirming the same action twice must not crash."""
        tool = ResetPasswordTool()
        tool._run(username="bob.smith", notify_user=False)

        action = registry.all_pending()[0]
        idem_key = action.payload.idempotency_key

        result1 = execute_confirmed(idem_key)
        assert result1.ok  # first confirm succeeds

        result2 = execute_confirmed(idem_key)
        assert not result2.ok  # second confirm: action already executed
        assert "already executed" in (result2.error or "").lower()

    def test_deny_nonexistent_action_safe(self):
        from guardrails.confirmation import deny_action

        existed = deny_action("nonexistent-key-abc123")
        assert existed is False


class TestToolResultNeverRaisesSchema:
    """ToolResult.to_agent_str() must always produce a string, never raise."""

    from tools.schemas import ToolResult

    def test_ok_false_no_error(self):
        from tools.schemas import ToolResult

        r = ToolResult(ok=False)  # error is None
        s = r.to_agent_str()
        assert isinstance(s, str)

    def test_ok_true_no_data(self):
        from tools.schemas import ToolResult

        r = ToolResult(ok=True)
        s = r.to_agent_str()
        assert s == "[SUCCESS]"
