import pytest

from core.policy import (
    ActionPolicy,
    PROTECTED_ACCOUNTS,
    check_action_allowed,
    check_password_reset_policy,
    check_ticket_close_policy,
    check_ticket_create_policy,
    MAX_TICKETS_PER_SESSION,
)


class TestCheckPasswordResetPolicy:
    def test_normal_user_returns_confirmation_required(self):
        policy, reason = check_password_reset_policy("jane.doe")
        assert policy == ActionPolicy.REQUIRE_CONFIRMATION

    @pytest.mark.parametrize("account", list(PROTECTED_ACCOUNTS))
    def test_protected_accounts_are_denied(self, account):
        policy, reason = check_password_reset_policy(account)
        assert policy == ActionPolicy.DENY
        assert "protected" in reason.lower()

    def test_case_insensitive_protected_check(self):
        policy, _ = check_password_reset_policy("ADMIN")
        assert policy == ActionPolicy.DENY

    def test_unauthorized_requester_role(self):
        policy, reason = check_password_reset_policy("jane.doe", requester_role="viewer")
        assert policy == ActionPolicy.DENY
        assert "permission" in reason.lower()

    def test_admin_role_allowed(self):
        policy, _ = check_password_reset_policy("jane.doe", requester_role="admin")
        assert policy == ActionPolicy.REQUIRE_CONFIRMATION


class TestCheckTicketClosePolicy:
    def test_open_ticket_requires_confirmation(self):
        policy, _ = check_ticket_close_policy("open")
        assert policy == ActionPolicy.REQUIRE_CONFIRMATION

    def test_already_closed_is_denied(self):
        policy, reason = check_ticket_close_policy("closed")
        assert policy == ActionPolicy.DENY
        assert "already closed" in reason.lower()

    def test_in_progress_requires_confirmation(self):
        policy, _ = check_ticket_close_policy("in_progress")
        assert policy == ActionPolicy.REQUIRE_CONFIRMATION


class TestCheckTicketCreatePolicy:
    def test_under_limit(self):
        policy, _ = check_ticket_create_policy(0)
        assert policy == ActionPolicy.REQUIRE_CONFIRMATION

    def test_at_limit_is_denied(self):
        policy, reason = check_ticket_create_policy(MAX_TICKETS_PER_SESSION)
        assert policy == ActionPolicy.DENY
        assert "limit" in reason.lower()

    def test_over_limit_is_denied(self):
        policy, _ = check_ticket_create_policy(MAX_TICKETS_PER_SESSION + 5)
        assert policy == ActionPolicy.DENY


class TestCheckActionAllowed:
    @pytest.mark.parametrize("action", ["delete_user", "purge_tickets", "drop_database"])
    def test_always_deny_actions(self, action):
        policy, _ = check_action_allowed(action)
        assert policy == ActionPolicy.DENY

    def test_normal_action_allowed(self):
        policy, _ = check_action_allowed("reset_password")
        assert policy == ActionPolicy.ALLOW
