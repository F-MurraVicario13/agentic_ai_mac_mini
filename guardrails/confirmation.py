"""
Two-phase confirmation gate for WRITE tools.

Phase 1 (inside tool._run): validate args, check policy, register PendingAction, return proposal.
Phase 2 (Streamlit approve click): call execute_confirmed(idem_key) — only then does the service call run.

The registry is a module-level singleton. For the single-user Streamlit deployment this is safe.
A multi-user deployment should move this to a per-session store (Redis, DB).
"""
from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from tools.schemas import ConfirmationPayload, ToolResult


@dataclass
class PendingAction:
    payload: ConfirmationPayload
    # Closure that captures validated args + service references; called on approval
    executor: Callable[[], ToolResult]
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class PendingActionRegistry:
    """Thread-safe store of actions awaiting human confirmation."""

    def __init__(self) -> None:
        self._store: dict[str, PendingAction] = {}
        self._lock = threading.Lock()

    def register(self, action: PendingAction) -> None:
        with self._lock:
            self._store[action.payload.idempotency_key] = action

    def get(self, idem_key: str) -> PendingAction | None:
        with self._lock:
            return self._store.get(idem_key)

    def pop(self, idem_key: str) -> PendingAction | None:
        with self._lock:
            return self._store.pop(idem_key, None)

    def all_pending(self) -> list[PendingAction]:
        with self._lock:
            return list(self._store.values())

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


# ---------------------------------------------------------------------------
# Module-level singletons
# ---------------------------------------------------------------------------

registry = PendingActionRegistry()
_current_session_id: str = "default"


def set_session_id(session_id: str) -> None:
    global _current_session_id
    _current_session_id = session_id


def get_session_id() -> str:
    return _current_session_id


def make_idempotency_key(tool_name: str, args: dict, session_id: str | None = None) -> str:
    sid = session_id or _current_session_id
    payload = json.dumps({"tool": tool_name, "args": args, "session": sid}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Phase 2 execution (called by Streamlit on approve click)
# ---------------------------------------------------------------------------

def execute_confirmed(idem_key: str) -> ToolResult:
    """
    Execute a previously proposed WRITE action.
    Idempotent: a second call for the same key returns a clean error (action already executed).
    """
    action = registry.pop(idem_key)
    if action is None:
        return ToolResult(
            ok=False,
            error="Action not found or already executed. Possible duplicate click.",
        )
    try:
        return action.executor()
    except Exception as exc:
        return ToolResult(ok=False, error=f"Execution failed: {exc}")


def deny_action(idem_key: str) -> bool:
    """Remove a pending action without executing it. Returns True if it existed."""
    action = registry.pop(idem_key)
    return action is not None
