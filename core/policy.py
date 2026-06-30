"""Action-level policy rules. Pure functions — no I/O, no LLM."""
from enum import Enum


class ActionPolicy(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_CONFIRMATION = "require_confirmation"


# Accounts the helpdesk tier may never reset
PROTECTED_ACCOUNTS: frozenset[str] = frozenset(
    {"admin", "root", "administrator", "svc-deploy", "svc-backup", "svc-monitoring"}
)

# Actions that are categorically off-limits
_ALWAYS_DENY: frozenset[str] = frozenset({"delete_user", "purge_tickets", "drop_database"})

MAX_TICKETS_PER_SESSION = 5


def check_password_reset_policy(
    username: str,
    requester_role: str = "helpdesk",
) -> tuple[ActionPolicy, str]:
    if username.lower() in PROTECTED_ACCOUNTS:
        return ActionPolicy.DENY, f"Account '{username}' is protected — cannot be reset via helpdesk"
    if requester_role not in ("helpdesk", "admin"):
        return ActionPolicy.DENY, "Requester lacks permission to reset passwords"
    return ActionPolicy.REQUIRE_CONFIRMATION, "OK"


def check_ticket_close_policy(ticket_status: str) -> tuple[ActionPolicy, str]:
    if ticket_status == "closed":
        return ActionPolicy.DENY, "Ticket is already closed"
    return ActionPolicy.REQUIRE_CONFIRMATION, "OK"


def check_ticket_create_policy(tickets_this_session: int) -> tuple[ActionPolicy, str]:
    if tickets_this_session >= MAX_TICKETS_PER_SESSION:
        return (
            ActionPolicy.DENY,
            f"Session ticket limit ({MAX_TICKETS_PER_SESSION}) reached — escalate to human agent",
        )
    return ActionPolicy.REQUIRE_CONFIRMATION, "OK"


def check_action_allowed(action: str) -> tuple[ActionPolicy, str]:
    if action in _ALWAYS_DENY:
        return ActionPolicy.DENY, f"Action '{action}' is categorically not permitted"
    return ActionPolicy.ALLOW, "OK"
