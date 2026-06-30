"""
Guardrail-layer policy enforcement.

This module is the boundary between the tool interface and core policy rules.
It adds runtime context (user exists, ticket exists) to the pure-function checks in core/policy.py.
"""
from core.policy import (  # re-export for convenience
    ActionPolicy,
    check_action_allowed,
    check_password_reset_policy,
    check_ticket_close_policy,
    check_ticket_create_policy,
)

__all__ = [
    "ActionPolicy",
    "check_action_allowed",
    "check_password_reset_policy",
    "check_ticket_close_policy",
    "check_ticket_create_policy",
    "enforce_write_allowed",
]


def enforce_write_allowed(action: str) -> tuple[bool, str]:
    """
    Top-level guard called before any WRITE tool registers a pending action.
    Returns (allowed, reason).
    """
    policy, reason = check_action_allowed(action)
    if policy == ActionPolicy.DENY:
        return False, reason
    return True, "OK"
