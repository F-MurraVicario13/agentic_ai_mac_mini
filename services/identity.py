from datetime import datetime, timezone

from .base import IdentityService


_SEED_USERS = [
    {
        "username": "jane.doe",
        "full_name": "Jane Doe",
        "email": "jane.doe@company.com",
        "status": "active",
        "roles": ["employee", "finance"],
        "department": "Finance",
    },
    {
        "username": "bob.smith",
        "full_name": "Bob Smith",
        "email": "bob.smith@company.com",
        "status": "active",
        "roles": ["employee", "it"],
        "department": "IT",
    },
    {
        "username": "alice.jones",
        "full_name": "Alice Jones",
        "email": "alice.jones@company.com",
        "status": "locked",
        "roles": ["employee", "hr"],
        "department": "HR",
    },
    {
        "username": "svc-deploy",
        "full_name": "Deployment Service Account",
        "email": "svc-deploy@company.com",
        "status": "active",
        "roles": ["service"],
        "department": "IT",
    },
]


class FakeIdentityService(IdentityService):
    """In-memory IAM. Persists only for process lifetime."""

    def __init__(self) -> None:
        self._users: dict[str, dict] = {u["username"]: dict(u) for u in _SEED_USERS}
        self._reset_log: list[dict] = []

    def get_user(self, username: str) -> dict | None:
        user = self._users.get(username)
        return dict(user) if user else None

    def user_exists(self, username: str) -> bool:
        return username in self._users

    def reset_password(self, username: str, temp_token: str, expiry: datetime) -> bool:
        if username not in self._users:
            raise KeyError(f"User '{username}' not found")
        self._reset_log.append(
            {
                "username": username,
                "reset_at": datetime.now(timezone.utc).isoformat(),
                "expiry": expiry.isoformat(),
                "token_prefix": temp_token[:8] + "...",  # never log full token
            }
        )
        # In a real system this would update the auth store
        self._users[username]["status"] = "active"
        return True

    def get_reset_log(self) -> list[dict]:
        return list(self._reset_log)
