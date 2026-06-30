"""Append-only JSONL audit log. Every proposed, confirmed, denied, and executed action is recorded."""
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import settings


class AuditLogger:
    def __init__(self, log_path: str | None = None) -> None:
        self._path = Path(log_path or settings.audit_log_path)
        self._lock = threading.Lock()

    def log(
        self,
        *,
        session_id: str,
        phase: str,
        tool_name: str | None = None,
        args: dict[str, Any] | None = None,
        request: str | None = None,
        idem_key: str | None = None,
        ok: bool | None = None,
        detail: str | None = None,
        executor: str | None = None,
    ) -> None:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "session": session_id,
            "phase": phase,
        }
        if request is not None:
            entry["request"] = request
        if tool_name is not None:
            entry["tool"] = tool_name
        if args is not None:
            entry["args"] = _sanitize_args(args)
        if idem_key is not None:
            entry["idem_key"] = idem_key
        if ok is not None:
            entry["ok"] = ok
        if detail is not None:
            entry["detail"] = detail
        if executor is not None:
            entry["executor"] = executor

        line = json.dumps(entry, default=str)
        with self._lock:
            with self._path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")

    def read_session(self, session_id: str) -> list[dict]:
        """Return all log entries for a session (for UI display)."""
        if not self._path.exists():
            return []
        entries = []
        with self._lock:
            with self._path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                        if entry.get("session") == session_id:
                            entries.append(entry)
                    except json.JSONDecodeError:
                        continue
        return entries


def _sanitize_args(args: dict) -> dict:
    """Never log passwords, tokens, or secrets."""
    _SENSITIVE = {"password", "token", "secret", "key", "credential"}
    return {
        k: ("***" if any(s in k.lower() for s in _SENSITIVE) else v)
        for k, v in args.items()
    }


# Module-level singleton
audit_logger = AuditLogger()
