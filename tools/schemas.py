"""
Pydantic v2 schemas for tool inputs and outputs.

Rules enforced here:
- Every constrained value (ticket ID, username, action type) uses a pattern or Enum.
- ToolResult is the ONLY type a tool ever returns (via its string serialization).
- ConfirmationPayload is the machine-readable unit that travels to the UI for approve/deny.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Shared output types
# ---------------------------------------------------------------------------


class ToolResult(BaseModel):
    """Universal return envelope for every tool. Never raises into the agent loop."""

    ok: bool
    data: dict[str, Any] | None = None
    error: str | None = None  # always a user-facing string, never a raw traceback
    requires_confirmation: bool = False
    confirmation_payload: ConfirmationPayload | None = None

    def to_agent_str(self) -> str:
        """Human-readable string the LLM sees as tool output."""
        if not self.ok:
            return f"[ERROR] {self.error}"
        if self.requires_confirmation and self.confirmation_payload:
            cp = self.confirmation_payload
            args_str = "\n".join(f"  {k}: {v}" for k, v in cp.validated_args.items())
            return (
                f"[PENDING CONFIRMATION] {cp.action_description}\n"
                f"Parameters:\n{args_str}\n"
                f"Idempotency key: {cp.idempotency_key}\n"
                "This action has NOT been executed. Tell the user it is awaiting their approval."
            )
        if self.data:
            return f"[SUCCESS]\n{self.data.get('formatted', str(self.data))}"
        return "[SUCCESS]"


class ConfirmationPayload(BaseModel):
    """Stored in the registry when a WRITE tool is proposed. Passed to the UI."""

    tool_name: str
    action_description: str  # plain English for the UI
    validated_args: dict[str, Any]
    idempotency_key: str


# Resolve forward reference now that ConfirmationPayload is defined
ToolResult.model_rebuild()


# ---------------------------------------------------------------------------
# READ tool input schemas
# ---------------------------------------------------------------------------

_TICKET_ID_RE = re.compile(r"^TKT-\d{8}-[A-Z0-9]{6}$")


class LookupTicketInput(BaseModel):
    ticket_id: str = Field(..., description="Ticket ID in format TKT-YYYYMMDD-XXXXXX")

    @field_validator("ticket_id")
    @classmethod
    def validate_ticket_id(cls, v: str) -> str:
        if not _TICKET_ID_RE.match(v):
            raise ValueError(
                "ticket_id must match TKT-YYYYMMDD-XXXXXX (e.g. TKT-20260630-AABB01)"
            )
        return v


class SearchKBInput(BaseModel):
    query: str = Field(..., min_length=2, max_length=200, description="Search query")
    max_results: int = Field(default=3, ge=1, le=10)


class CheckStatusInput(BaseModel):
    component: str = Field(
        ...,
        description="System component to check status for",
    )

    @field_validator("component")
    @classmethod
    def validate_component(cls, v: str) -> str:
        normalized = v.lower().strip()
        if not normalized:
            raise ValueError("component cannot be empty")
        return normalized


class ListTicketsInput(BaseModel):
    requester: str | None = Field(
        default=None,
        description="Filter by requester username (optional)",
    )


# ---------------------------------------------------------------------------
# WRITE tool input schemas
# ---------------------------------------------------------------------------

_USERNAME_RE = re.compile(r"^[a-z][a-z0-9._-]{0,62}[a-z0-9]$|^[a-z]$")


class ResetPasswordInput(BaseModel):
    username: str = Field(
        ...,
        description="The username of the account to reset (lowercase, no spaces)",
    )
    notify_user: bool = Field(
        default=True,
        description="Whether to notify the user by email after reset",
    )

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        v = v.lower().strip()
        if not _USERNAME_RE.match(v):
            raise ValueError(
                "username must be lowercase letters, digits, dots, underscores, or hyphens"
            )
        return v


class TicketPriorityEnum(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class CreateTicketInput(BaseModel):
    subject: str = Field(..., min_length=5, max_length=120)
    description: str = Field(..., min_length=10, max_length=2000)
    priority: TicketPriorityEnum = Field(default=TicketPriorityEnum.medium)
    requester: str = Field(
        ...,
        description="Username of the person requesting support",
    )

    @field_validator("requester")
    @classmethod
    def validate_requester(cls, v: str) -> str:
        v = v.lower().strip()
        if not _USERNAME_RE.match(v):
            raise ValueError("requester must be a valid username")
        return v


class CloseTicketInput(BaseModel):
    ticket_id: str = Field(..., description="Ticket ID in format TKT-YYYYMMDD-XXXXXX")
    resolution: str = Field(..., min_length=10, max_length=500)

    @field_validator("ticket_id")
    @classmethod
    def validate_ticket_id(cls, v: str) -> str:
        if not _TICKET_ID_RE.match(v):
            raise ValueError(
                "ticket_id must match TKT-YYYYMMDD-XXXXXX (e.g. TKT-20260630-AABB01)"
            )
        return v
