"""Shared rate limiter, keyed by the caller's real IP address.

The app runs behind Render's reverse proxy, so ``request.client.host`` is the
proxy, not the visitor. Keying on it would make every visitor share one
bucket: three demo scans a day for the whole internet.

Render puts Cloudflare in front of every service. Cloudflare sets
``CF-Connecting-IP`` to the visitor's address and overwrites any value the
client sent, so that header is used when present (``CLIENT_IP_HEADER``; set it
to an empty string on hosts without Cloudflare, where a client could fake it).

Otherwise the key comes from ``X-Forwarded-For``. Each proxy *appends* the
address it received the request from, and a client can send its own fake
entries at the front, so the trustworthy entry is counted from the right:
``TRUSTED_PROXY_HOPS`` is the number of proxies that append to it.

Tunable per-route with ``@limiter.limit("N/unit")``. The default limits are a
safety net against runaway clients on routes without their own limit.
"""

from __future__ import annotations

import ipaddress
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


def _bucket(address: str) -> str:
    """One key per customer: a whole /64 for IPv6, the address itself for IPv4.

    An ordinary IPv6 connection owns at least a /64, so keying on the full
    address would give one person 2^64 separate limits.
    """
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address[:64]
    if ip.version == 4:
        return str(ip)
    if ip.ipv4_mapped:
        return str(ip.ipv4_mapped)
    return str(ipaddress.ip_network((int(ip), 64), strict=False))


def client_ip(request: Request) -> str:
    """Best-effort visitor IP behind Cloudflare or ``TRUSTED_PROXY_HOPS`` proxies."""
    header = os.environ.get("CLIENT_IP_HEADER", "cf-connecting-ip").strip()
    if header:
        value = request.headers.get(header, "").strip()
        if value:
            return _bucket(value)
    hops = _trusted_hops()
    forwarded = request.headers.get("x-forwarded-for", "")
    chain = [part.strip() for part in forwarded.split(",") if part.strip()]
    if hops and chain:
        # Fewer entries than hops means the header is short; take the oldest.
        return _bucket(chain[-hops] if len(chain) >= hops else chain[0])
    return _bucket(request.client.host) if request.client else "unknown"


limiter = Limiter(
    key_func=client_ip,
    default_limits=["5000/day", "600/hour"],
    # The default ("url") gives every /{job_id}/ its own bucket, so random ids
    # would never be limited and each would leave counters in memory.
    key_style="endpoint",
)


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Return 429 as ``{"detail": ...}``, like every other API error."""
    response = JSONResponse({"detail": str(exc.detail)}, status_code=429)
    return request.app.state.limiter._inject_headers(response, request.state.view_rate_limit)
