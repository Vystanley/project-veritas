"""Unit tests for the rate limiter's client-IP detection and 429 format.

Self-contained: no database, no running server, no API keys.
"""

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.datastructures import Headers

from rate_limit import client_ip, rate_limit_exceeded_handler


def make_request(xff: str | None = None, peer: str = "10.0.0.1") -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff is not None else []
    return Request({"type": "http", "headers": Headers(raw=headers).raw, "client": (peer, 1234)})


@pytest.mark.parametrize(
    ("xff", "hops", "expected"),
    [
        (None, "1", "10.0.0.1"),                 # no proxy header -> socket peer
        ("203.0.113.5", "1", "203.0.113.5"),      # Render adds the visitor
        ("6.6.6.6, 203.0.113.5", "1", "203.0.113.5"),  # spoofed entry is ignored
        ("203.0.113.5, 172.64.0.1", "2", "203.0.113.5"),  # extra proxy in front
        ("203.0.113.5", "3", "203.0.113.5"),      # short chain -> oldest entry
        ("203.0.113.5", "0", "10.0.0.1"),         # proxies not trusted
        ("203.0.113.5", "junk", "203.0.113.5"),   # bad config falls back to 1
    ],
)
def test_client_ip(monkeypatch, xff, hops, expected):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", hops)
    assert client_ip(make_request(xff)) == expected


def test_cloudflare_header_wins_over_forwarded_for(monkeypatch):
    monkeypatch.delenv("CLIENT_IP_HEADER", raising=False)
    request = Request({
        "type": "http",
        "headers": Headers({"cf-connecting-ip": "198.51.100.7", "x-forwarded-for": "6.6.6.6, 10.1.1.1"}).raw,
        "client": ("10.0.0.1", 1234),
    })
    assert client_ip(request) == "198.51.100.7"
    monkeypatch.setenv("CLIENT_IP_HEADER", "")  # hosts without Cloudflare
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    assert client_ip(request) == "10.1.1.1"


@pytest.fixture
def client():
    limiter = Limiter(key_func=client_ip)
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    @app.post("/demo")
    # Same order as routes/fact_check.py: per-visitor limit is checked first.
    @limiter.limit("3/day", key_func=lambda request: "total", error_message="global limit")
    @limiter.limit("2/day", error_message="per-visitor limit")
    async def demo(request: Request):
        return {"ok": True}

    return TestClient(app)


def test_visitors_get_separate_buckets_and_a_shared_cap(client):
    alice = {"X-Forwarded-For": "198.51.100.1"}
    bob = {"X-Forwarded-For": "198.51.100.2"}

    assert client.post("/demo", headers=alice).status_code == 200
    assert client.post("/demo", headers=alice).status_code == 200

    blocked = client.post("/demo", headers=alice)
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "per-visitor limit"}

    # Bob is not affected by Alice's usage...
    assert client.post("/demo", headers=bob).status_code == 200
    # ...but the shared daily cap (3) is now reached.
    capped = client.post("/demo", headers=bob)
    assert capped.status_code == 429
    assert capped.json() == {"detail": "global limit"}
