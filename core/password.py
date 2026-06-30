import re
import secrets
import string
from datetime import datetime, timedelta, timezone

_MIN_LENGTH = 12
_MAX_LENGTH = 128
_TEMP_TOKEN_BYTES = 32
_TEMP_TOKEN_EXPIRY_HOURS = 4
_TEMP_PWD_LENGTH = 16
_ALPHABET = string.ascii_letters + string.digits + "!@#$%^&*"


def validate_password_policy(password: str) -> tuple[bool, str]:
    """Pure: returns (valid, reason)."""
    if len(password) < _MIN_LENGTH:
        return False, f"Must be at least {_MIN_LENGTH} characters"
    if len(password) > _MAX_LENGTH:
        return False, f"Must be at most {_MAX_LENGTH} characters"
    if not re.search(r"[A-Z]", password):
        return False, "Must contain at least one uppercase letter"
    if not re.search(r"[a-z]", password):
        return False, "Must contain at least one lowercase letter"
    if not re.search(r"\d", password):
        return False, "Must contain at least one digit"
    if not re.search(r"[^a-zA-Z0-9]", password):
        return False, "Must contain at least one special character"
    return True, "OK"


def generate_temp_token() -> tuple[str, datetime]:
    """Returns (token, expiry_utc). Cryptographically safe."""
    token = secrets.token_urlsafe(_TEMP_TOKEN_BYTES)
    expiry = datetime.now(timezone.utc) + timedelta(hours=_TEMP_TOKEN_EXPIRY_HOURS)
    return token, expiry


def generate_temp_password() -> str:
    """Generate a policy-compliant temporary password."""
    while True:
        pwd = "".join(secrets.choice(_ALPHABET) for _ in range(_TEMP_PWD_LENGTH))
        ok, _ = validate_password_policy(pwd)
        if ok:
            return pwd
