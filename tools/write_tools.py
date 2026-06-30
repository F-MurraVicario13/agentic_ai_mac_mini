"""
WRITE tools — state-changing, require human confirmation before execution.

Flow:
  1. _run() validates input, checks policy, registers PendingAction.
  2. Returns a [PENDING CONFIRMATION] string so the agent knows to stop and wait.
  3. Streamlit calls execute_confirmed(idem_key) on approve click.
  4. Only then does the service call run.

The LLM NEVER triggers the service call directly.
"""
from __future__ import annotations

from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel

import services
from core.password import generate_temp_token
from core.policy import ActionPolicy
from guardrails.audit import audit_logger
from guardrails.confirmation import (
    PendingAction,
    get_session_id,
    make_idempotency_key,
    registry,
)
from guardrails.policy import (
    check_password_reset_policy,
    check_ticket_close_policy,
    check_ticket_create_policy,
)
from tools.schemas import (
    CloseTicketInput,
    ConfirmationPayload,
    CreateTicketInput,
    ResetPasswordInput,
    ToolResult,
)


class ResetPasswordTool(BaseTool):
    name: str = "reset_password"
    description: str = (
        "Reset the password for a user account. "
        "Generates a temporary password and notifies the user. "
        "REQUIRES human confirmation before executing."
    )
    args_schema: Type[BaseModel] = ResetPasswordInput

    def _run(self, username: str, notify_user: bool = True) -> str:
        session = get_session_id()
        args = {"username": username, "notify_user": notify_user}
        audit_logger.log(
            session_id=session, phase="TOOL_CALLED", tool_name=self.name, args=args
        )

        # 1. Existence check
        if not services.identity.user_exists(username):
            result = ToolResult(ok=False, error=f"User '{username}' not found in the directory")
            _log_result(session, self.name, result)
            return result.to_agent_str()

        # 2. Policy check
        policy, reason = check_password_reset_policy(username)
        if policy == ActionPolicy.DENY:
            result = ToolResult(ok=False, error=reason)
            _log_result(session, self.name, result)
            return result.to_agent_str()

        # 3. Build executor closure (captures validated args, NOT executed yet)
        def _do_reset() -> ToolResult:
            try:
                token, expiry = generate_temp_token()
                services.identity.reset_password(username, token, expiry)
                return ToolResult(
                    ok=True,
                    data={
                        "formatted": (
                            f"Password reset for '{username}'.\n"
                            f"A temporary password has been generated"
                            + (f" and the user notified by email." if notify_user else ".")
                            + f"\nThe temporary access expires at {expiry.strftime('%Y-%m-%d %H:%M UTC')}."
                        )
                    },
                )
            except Exception as exc:
                return ToolResult(ok=False, error=f"Reset failed: {exc}")

        # 4. Register pending action
        idem_key = make_idempotency_key(self.name, args, session)
        payload = ConfirmationPayload(
            tool_name=self.name,
            action_description=f"Reset password for user '{username}'",
            validated_args=args,
            idempotency_key=idem_key,
        )
        registry.register(PendingAction(payload=payload, executor=_do_reset))

        audit_logger.log(
            session_id=session,
            phase="PROPOSED",
            tool_name=self.name,
            args=args,
            idem_key=idem_key,
        )

        result = ToolResult(
            ok=True,
            requires_confirmation=True,
            confirmation_payload=payload,
        )
        return result.to_agent_str()


class CreateTicketTool(BaseTool):
    name: str = "create_ticket"
    description: str = (
        "Create a new IT helpdesk support ticket. "
        "REQUIRES human confirmation before executing."
    )
    args_schema: Type[BaseModel] = CreateTicketInput

    def _run(
        self,
        subject: str,
        description: str,
        priority: str = "medium",
        requester: str = "unknown",
    ) -> str:
        session = get_session_id()
        args = {
            "subject": subject,
            "description": description,
            "priority": priority,
            "requester": requester,
        }
        audit_logger.log(
            session_id=session, phase="TOOL_CALLED", tool_name=self.name, args=args
        )

        # Count tickets already created this session (check in-memory state)
        existing = services.ticketing.list_tickets(requester=requester)
        session_tickets = len([t for t in existing if t.get("status") == "open"])
        policy, reason = check_ticket_create_policy(session_tickets)
        if policy == ActionPolicy.DENY:
            result = ToolResult(ok=False, error=reason)
            _log_result(session, self.name, result)
            return result.to_agent_str()

        def _do_create() -> ToolResult:
            try:
                ticket = services.ticketing.create_ticket(
                    subject=subject,
                    description=description,
                    priority=priority,
                    requester=requester,
                )
                from core.formatting import format_ticket

                return ToolResult(
                    ok=True,
                    data={"formatted": f"Ticket created:\n{format_ticket(ticket)}", "ticket_id": ticket["id"]},
                )
            except Exception as exc:
                return ToolResult(ok=False, error=f"Create failed: {exc}")

        idem_key = make_idempotency_key(self.name, args, session)
        payload = ConfirmationPayload(
            tool_name=self.name,
            action_description=f"Create ticket: '{subject}' (priority: {priority})",
            validated_args=args,
            idempotency_key=idem_key,
        )
        registry.register(PendingAction(payload=payload, executor=_do_create))

        audit_logger.log(
            session_id=session, phase="PROPOSED", tool_name=self.name, args=args, idem_key=idem_key
        )

        result = ToolResult(ok=True, requires_confirmation=True, confirmation_payload=payload)
        return result.to_agent_str()


class CloseTicketTool(BaseTool):
    name: str = "close_ticket"
    description: str = (
        "Close an existing helpdesk ticket with a resolution summary. "
        "REQUIRES human confirmation before executing."
    )
    args_schema: Type[BaseModel] = CloseTicketInput

    def _run(self, ticket_id: str, resolution: str) -> str:
        session = get_session_id()
        args = {"ticket_id": ticket_id, "resolution": resolution}
        audit_logger.log(
            session_id=session, phase="TOOL_CALLED", tool_name=self.name, args=args
        )

        # Existence + status check
        ticket = services.ticketing.get_ticket(ticket_id)
        if ticket is None:
            result = ToolResult(ok=False, error=f"Ticket '{ticket_id}' not found")
            _log_result(session, self.name, result)
            return result.to_agent_str()

        policy, reason = check_ticket_close_policy(ticket["status"])
        if policy == ActionPolicy.DENY:
            result = ToolResult(ok=False, error=reason)
            _log_result(session, self.name, result)
            return result.to_agent_str()

        def _do_close() -> ToolResult:
            try:
                updated = services.ticketing.close_ticket(ticket_id, resolution)
                from core.formatting import format_ticket

                return ToolResult(
                    ok=True,
                    data={"formatted": f"Ticket closed:\n{format_ticket(updated)}"},
                )
            except Exception as exc:
                return ToolResult(ok=False, error=f"Close failed: {exc}")

        idem_key = make_idempotency_key(self.name, args, session)
        payload = ConfirmationPayload(
            tool_name=self.name,
            action_description=f"Close ticket {ticket_id}",
            validated_args=args,
            idempotency_key=idem_key,
        )
        registry.register(PendingAction(payload=payload, executor=_do_close))

        audit_logger.log(
            session_id=session, phase="PROPOSED", tool_name=self.name, args=args, idem_key=idem_key
        )

        result = ToolResult(ok=True, requires_confirmation=True, confirmation_payload=payload)
        return result.to_agent_str()


def _log_result(session: str, tool_name: str, result: ToolResult) -> None:
    audit_logger.log(
        session_id=session,
        phase="TOOL_RESULT",
        tool_name=tool_name,
        ok=result.ok,
        detail=result.error if not result.ok else None,
    )
