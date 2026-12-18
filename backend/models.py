"""Pydantic request/response models."""

from typing import List, Optional
from urllib.parse import urlsplit

from pydantic import BaseModel, EmailStr, Field, field_validator

# Hosts Veritas reads videos from (subdomains like www., m., vm. included).
# The backend checks this itself: the clients' checks are only for UX, and
# anything else would let callers point the downloader at arbitrary servers.
ALLOWED_VIDEO_HOSTS = (
    "tiktok.com", "instagram.com", "youtube.com", "youtu.be",
    "facebook.com", "fb.watch", "x.com", "twitter.com", "linkedin.com",
)
UNSUPPORTED_LINK = (
    "Veritas reads TikTok, Instagram, X, Facebook, YouTube and LinkedIn videos. "
    "Paste a full link to one of those."
)


def validate_video_url(value: str) -> str:
    url = value.strip()
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise ValueError(UNSUPPORTED_LINK)
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise ValueError(UNSUPPORTED_LINK) from None
    host = (parts.hostname or "").lower().rstrip(".")
    allowed = any(host == h or host.endswith("." + h) for h in ALLOWED_VIDEO_HOSTS)
    if parts.scheme not in ("http", "https") or not allowed or parts.username or parts.password or port not in (None, 80, 443):
        raise ValueError(UNSUPPORTED_LINK)
    return url


class UserRegister(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    # bcrypt only reads the first 72 bytes; longer passwords would be cut silently.
    password: str = Field(min_length=6, max_length=72)
    consent_accepted: bool = False


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    email_verified: bool = False


class AuthResponse(BaseModel):
    token: str
    user: UserResponse
    verification_code: Optional[str] = None  # Only in mock mode


class VerifyEmailRequest(BaseModel):
    code: str = Field(max_length=12)


class ResendCodeRequest(BaseModel):
    email: str


class FactCheckRequest(BaseModel):
    video_url: str = Field(max_length=2048)

    @field_validator("video_url")
    @classmethod
    def _allowed_host(cls, value: str) -> str:
        return validate_video_url(value)


class ClaimResult(BaseModel):
    is_primary: bool = False
    excerpts: dict[str, str] = Field(default_factory=dict)
    claim: str
    verdict: str
    explanation: str
    sources: List[str] = []


class DeepfakeResult(BaseModel):
    is_deepfake: bool
    confidence: int
    risk_level: str  # "low", "medium", "high"
    analysis: str
    indicators: List[str] = []


class ReverseImageResult(BaseModel):
    enabled: bool = False
    frame_url: Optional[str] = None
    matches: List[dict] = []
    earliest_date: Optional[str] = None
    note: str = ""


class FactCheckResponse(BaseModel):
    id: str
    overall_verdict: str
    confidence_score: int
    summary: str
    transcript: str
    visual_description: Optional[str] = None
    claims: List[ClaimResult]
    sources: List[dict] = []
    deepfake: DeepfakeResult
    reverse_image: Optional[ReverseImageResult] = None
    video_url: str
    created_at: str


class SubscriptionStatus(BaseModel):
    plan: str
    scans_used: int
    scans_remaining: int
    is_premium: bool
    expires_at: Optional[str] = None
    period_resets_at: str
    bonus_scans: int = 0


class CheckoutRequest(BaseModel):
    plan: str = Field(max_length=40)
    origin_url: str = Field(max_length=300)


class ReferralApplyRequest(BaseModel):
    referral_code: str = Field(max_length=32)


class PushTokenRequest(BaseModel):
    push_token: str = Field(max_length=300)
