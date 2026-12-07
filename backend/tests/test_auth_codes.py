"""Unit tests for verification-code generation. No database needed."""

import os

for _key in ("MONGO_URL", "DB_NAME", "JWT_SECRET", "ANTHROPIC_API_KEY"):
    os.environ.setdefault(_key, "mongodb://localhost:27017" if _key == "MONGO_URL" else "test")

from routes.auth import generate_verification_code  # noqa: E402
from services.referral import generate_referral_code  # noqa: E402


def test_verification_code_is_six_digits():
    codes = {generate_verification_code() for _ in range(500)}
    assert all(len(c) == 6 and c.isdigit() for c in codes)
    # Leading zeros are allowed (000000-099999 were never issued before).
    assert len(codes) > 450


def test_referral_code_shape():
    code = generate_referral_code()
    assert len(code) == 8 and code.isalnum() and code.upper() == code
