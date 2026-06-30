from .base import StatusService


_SEED_STATUS: dict[str, dict] = {
    "email": {
        "healthy": True,
        "message": "Exchange Online operational",
        "last_checked": "2026-06-30T11:55:00Z",
    },
    "vpn": {
        "healthy": True,
        "message": "Cisco AnyConnect gateway operational",
        "last_checked": "2026-06-30T11:55:00Z",
    },
    "active_directory": {
        "healthy": True,
        "message": "All domain controllers responding",
        "last_checked": "2026-06-30T11:55:00Z",
    },
    "file_server": {
        "healthy": False,
        "message": "Degraded — NAS-02 storage node offline, failover active",
        "last_checked": "2026-06-30T11:50:00Z",
    },
    "ticketing": {
        "healthy": True,
        "message": "ServiceNow operational",
        "last_checked": "2026-06-30T11:55:00Z",
    },
    "print_services": {
        "healthy": True,
        "message": "Print server operational",
        "last_checked": "2026-06-30T11:55:00Z",
    },
}


class FakeStatusService(StatusService):
    """In-memory system status. Mutate _statuses to simulate incidents."""

    def __init__(self) -> None:
        self._statuses: dict[str, dict] = {k: dict(v) for k, v in _SEED_STATUS.items()}

    def get_component_status(self, component: str) -> dict | None:
        normalized = component.lower().replace(" ", "_").replace("-", "_")
        status = self._statuses.get(normalized)
        return dict(status) if status else None

    def get_all_statuses(self) -> dict[str, dict]:
        return {k: dict(v) for k, v in self._statuses.items()}

    def set_status(self, component: str, healthy: bool, message: str) -> None:
        """Test/demo helper to simulate status changes."""
        from datetime import datetime, timezone

        self._statuses[component] = {
            "healthy": healthy,
            "message": message,
            "last_checked": datetime.now(timezone.utc).isoformat(),
        }
