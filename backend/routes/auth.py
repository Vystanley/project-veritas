"""Auth routes: register, login, email verification, /me."""

import hmac
import logging
import re
import secrets
import uuid
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from limits import parse as parse_limit
from limits.storage import MemoryStorage
from limits.strategies import FixedWindowRateLimiter
from starlette.concurrency import run_in_threadpool

from auth import create_token, get_current_user, hash_password, verify_password
from config import (
    ACCOUNT_REUSE_COOLDOWN_DAYS,
    EMAIL_MOCK_MODE,
    VERIFICATION_CODE_EXPIRY_MINUTES,
)
from database import db
from models import (
    AuthResponse,
    UserLogin,
    UserRegister,
    UserResponse,
    VerifyEmailRequest,
)
from rate_limit import limiter
from services.referral import ensure_referral_code

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth")

# Wrong passwords per account, whatever addresses they come from. The per-IP
# limit alone lets many addresses guess at one account together.
_login_failures = FixedWindowRateLimiter(MemoryStorage())
_FAILURES_PER_ACCOUNT = parse_limit("20/15minutes")

VALID_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


def generate_verification_code() -> str:
    """Six-digit code from a cryptographically secure source."""
    return f"{secrets.randbelow(1_000_000):06d}"


async def issue_verification_code(user_id: str, email: str) -> str:
    """Replace any pending code for this user with a fresh one."""
    code = generate_verification_code()
    now = datetime.now(timezone.utc)
    await db.verification_codes.delete_many({"user_id": user_id})
    await db.verification_codes.insert_one({
        "user_id": user_id,
        "email": email,
        "code": code,
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=VERIFICATION_CODE_EXPIRY_MINUTES)).isoformat(),
    })
    # Never log the code itself: logs are kept and read by more people than the user.
    logger.info("Verification code issued for user %s (mock mode: %s)", user_id, EMAIL_MOCK_MODE)
    return code


@router.post("/register", response_model=AuthResponse)
@limiter.limit("5/hour")
async def register(request: Request, data: UserRegister):
    if not data.consent_accepted:
        raise HTTPException(status_code=400, detail="You must accept the Terms & Conditions to create an account")
    if not VALID_EMAIL_RE.match(data.email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address")
    deleted = await db.deleted_accounts.find_one({"email": data.email}, {"_id": 0})
    if deleted:
        deleted_at = datetime.fromisoformat(deleted["deleted_at"])
        days_since = (datetime.now(timezone.utc) - deleted_at).days
        if days_since < ACCOUNT_REUSE_COOLDOWN_DAYS:
            remaining = ACCOUNT_REUSE_COOLDOWN_DAYS - days_since
            raise HTTPException(
                status_code=400,
                detail=f"This email was recently used on a deleted account. You can re-register in {remaining} day(s).",
            )
    if await db.users.find_one({"email": data.email}):
        raise HTTPException(status_code=400, detail="Email already registered")
    # bcrypt is slow on purpose; on the event loop it would stall every request.
    password_hash = await run_in_threadpool(hash_password, data.password)
    user_id = str(uuid.uuid4())
    await db.users.insert_one({
        "id": user_id,
        "name": data.name,
        "email": data.email,
        "password_hash": password_hash,
        "email_verified": False,
        "consent_accepted": True,
        "consent_accepted_at": datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await ensure_referral_code(user_id)
    code = await issue_verification_code(user_id, data.email)
    return AuthResponse(
        token=create_token(user_id),
        user=UserResponse(id=user_id, name=data.name, email=data.email, email_verified=False),
        verification_code=code if EMAIL_MOCK_MODE else None,
    )


@router.post("/verify-email")
@limiter.limit("10/15minutes")
async def verify_email(request: Request, data: VerifyEmailRequest, user=Depends(get_current_user)):
    record = await db.verification_codes.find_one({"user_id": user["id"]}, {"_id": 0})
    if not record:
        raise HTTPException(status_code=400, detail="No verification code found. Please request a new one.")
    expires = datetime.fromisoformat(record["expires_at"])
    if datetime.now(timezone.utc) > expires:
        raise HTTPException(status_code=400, detail="Verification code has expired. Please request a new one.")
    if not hmac.compare_digest(str(record["code"]), data.code.strip()):
        raise HTTPException(status_code=400, detail="Invalid verification code. Please try again.")
    await db.users.update_one({"id": user["id"]}, {"$set": {"email_verified": True}})
    await db.verification_codes.delete_many({"user_id": user["id"]})
    return {"success": True, "message": "Email verified successfully!"}


@router.post("/resend-code")
@limiter.limit("5/hour")
async def resend_verification_code(request: Request, user=Depends(get_current_user)):
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0})
    if u and u.get("email_verified"):
        raise HTTPException(status_code=400, detail="Email is already verified")
    code = await issue_verification_code(user["id"], user["email"])
    mock_code = code if EMAIL_MOCK_MODE else None
    return {"success": True, "message": "Verification code sent!", "verification_code": mock_code}


@router.post("/login")
@limiter.limit("10/minute")
async def login(request: Request, data: UserLogin):
    user = await db.users.find_one({"email": data.email}, {"_id": 0})
    account = data.email.lower()
    if not _login_failures.test(_FAILURES_PER_ACCOUNT, account):
        raise HTTPException(status_code=429, detail="Too many wrong passwords. Try again in 15 minutes.")
    if not user or not await run_in_threadpool(verify_password, data.password, user["password_hash"]):
        _login_failures.hit(_FAILURES_PER_ACCOUNT, account)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    verified = user.get("email_verified", False)

    base_response = {
        "token": create_token(user["id"]),
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "email_verified": verified,
        },
    }

    if not verified:
        code = await issue_verification_code(user["id"], user["email"])
        if EMAIL_MOCK_MODE:
            base_response["verification_code"] = code

    return base_response


@router.get("/me", response_model=UserResponse)
async def get_me(user=Depends(get_current_user)):
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0})
    verified = u.get("email_verified", False) if u else False
    return UserResponse(id=user["id"], name=user["name"], email=user["email"], email_verified=verified)
