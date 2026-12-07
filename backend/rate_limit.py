"""Shared rate limiter, keyed by the caller's real IP address.

The app runs behind Render's reverse proxy, so ``request.client.host`` is the
proxy, not the visitor. Keying on it would make every visitor share one
bucket: three demo scans a day for the whole internet. Instead the key comes
from ``X-Forwarded-For``.

Each proxy *appends* the address it received the request from, and a client
can send its own fake entries at the front. So the trustworthy entry is
counted from the right: with ``TRUSTED_PROXY_HOPS=1`` (Render alone) it is the
last one. If another proxy (e.g. Cloudflare) sits in front, raise the value.

Tunable per-route with ``@limiter.limit("N/unit")``. The default limits are a
safety net against runaway clients on routes without their own limit.
"""

from __future__ import annotations

import os

from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded


def _trusted_hops() -> int:
    try:
        return max(0, int(os.environ.get("TRUSTED_PROXY_HOPS", "1")))
    except ValueError:
        return 1


def client_ip(request: Request) -> str:
    """Best-effort visitor IP behind ``TRUSTED_PROXY_HOPS`` reverse proxies."""
    hops = _trusted_hops()
    forwarded = request.headers.get("x-forwarded-for", "")
    chain = [part.strip() for part in forwarded.split(",") if part.strip()]
    if hops and chain:
        # Fewer entries than hops means the header is short; take the oldest.
        return chain[-hops] if len(chain) >= hops else chain[0]
    return request.client.host if request.client else "unknown"


limiter = Limiter(
    key_func=client_ip,
    default_limits=["5000/day", "600/hour"],
)


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Return 429 as ``{"detail": ...}``, like every other API error."""
    response = JSONResponse({"detail": str(exc.detail)}, status_code=429)
    return request.app.state.limiter._inject_headers(response, request.state.view_rate_limit)
