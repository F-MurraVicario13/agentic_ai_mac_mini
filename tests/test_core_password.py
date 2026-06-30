import re
from datetime import datetime, timezone

import pytest

from core.password import (
    generate_temp_password,
    generate_temp_token,
    validate_password_policy,
)


class TestValidatePasswordPolicy:
    def test_valid_password(self):
        ok, reason = validate_password_policy("Abcdef123!")
        assert ok
        assert reason == "OK"

    @pytest.mark.parametrize(
        "pwd,fragment",
        [
            ("short1!", "12 characters"),          # too short
            ("alllowercase1!", "uppercase"),         # no uppercase
            ("ALLUPPERCASE1!", "lowercase"),         # no lowercase
            ("NoDigitsHere!", "digit"),              # no digit
            ("NoSpecialChar1", "special"),           # no special char
        ],
    )
    def test_invalid_passwords(self, pwd, fragment):
        ok, reason = validate_password_policy(pwd)
        assert not ok
        assert fragment.lower() in reason.lower()

    def test_too_long(self):
        ok, reason = validate_password_policy("Aa1!" + "x" * 200)
        assert not ok
        assert "128" in reason


class TestGenerateTempToken:
    def test_returns_token_and_future_expiry(self):
        token, expiry = generate_temp_token()
        assert isinstance(token, str)
        assert len(token) > 20
        assert expiry > datetime.now(timezone.utc)

    def test_tokens_are_unique(self):
        tokens = {generate_temp_token()[0] for _ in range(20)}
        assert len(tokens) == 20


class TestGenerateTempPassword:
    def test_policy_compliant(self):
        for _ in range(20):
            pwd = generate_temp_password()
            ok, reason = validate_password_policy(pwd)
            assert ok, f"Generated non-compliant password: {reason}"

    def test_length(self):
        pwd = generate_temp_password()
        assert 12 <= len(pwd) <= 128
