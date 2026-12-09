"""Unit tests for payment fulfilment and the Stripe routes.

Self-contained: an in-memory stand-in replaces MongoDB and Stripe is never called.
"""

import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timedelta, timezone

# config.py requires these at import time; values are irrelevant here.
for _key in ("MONGO_URL", "DB_NAME", "JWT_SECRET", "ANTHROPIC_API_KEY"):
    os.environ.setdefault(_key, "mongodb://localhost:27017" if _key == "MONGO_URL" else "test")

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import routes.payments as payments_routes
import services.payments as payments_service
from auth import get_current_user
from services.payments import new_expiry


# ---------------------------------------------------------------- fake Mongo

def _matches(doc, query):
    for key, cond in query.items():
        if isinstance(cond, dict) and "$ne" in cond:
            if doc.get(key) == cond["$ne"]:
                return False
        elif doc.get(key) != cond:
            return False
    return True


class FakeCollection:
    def __init__(self, docs=None):
        self.docs = list(docs or [])

    async def find_one(self, query, projection=None):
        return next((dict(d) for d in self.docs if _matches(d, query)), None)

    async def find_one_and_update(self, query, update, projection=None):
        for d in self.docs:
            if _matches(d, query):
                before = dict(d)
                d.update(update["$set"])
                return before
        return None

    async def update_one(self, query, update, upsert=False):
        for d in self.docs:
            if _matches(d, query):
                d.update(update["$set"])
                return
        if upsert:
            self.docs.append({**query, **update["$set"]})


class FakeDB:
    def __init__(self, transactions=(), subscriptions=()):
        self.payment_transactions = FakeCollection(transactions)
        self.subscriptions = FakeCollection(subscriptions)


@pytest.fixture
def fake_db(monkeypatch):
    db = FakeDB(transactions=[{"session_id": "cs_1", "user_id": "alice", "plan": "premium_monthly", "payment_status": "pending"}])
    monkeypatch.setattr(payments_service, "db", db)
    monkeypatch.setattr(payments_routes, "db", db)
    return db


# ---------------------------------------------------------------- fulfilment

@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_new_expiry_starts_now_for_free_users():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert new_expiry({"plan": "free"}, 30, now) == now + timedelta(days=30)


def test_new_expiry_extends_active_premium():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    current = {"plan": "premium_monthly", "expires_at": (now + timedelta(days=10)).isoformat()}
    assert new_expiry(current, 30, now) == now + timedelta(days=40)


def test_new_expiry_ignores_expired_premium():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    current = {"plan": "premium_monthly", "expires_at": (now - timedelta(days=3)).isoformat()}
    assert new_expiry(current, 30, now) == now + timedelta(days=30)


@pytest.mark.anyio
async def test_fulfil_is_idempotent(fake_db):
    assert await payments_service.fulfil_paid_session("cs_1") is True
    assert await payments_service.fulfil_paid_session("cs_1") is False  # webhook + poll race
    assert fake_db.payment_transactions.docs[0]["payment_status"] == "paid"
    [sub] = fake_db.subscriptions.docs
    assert sub["user_id"] == "alice" and sub["plan"] == "premium_monthly"


@pytest.mark.anyio
async def test_fulfil_unknown_session(fake_db):
    assert await payments_service.fulfil_paid_session("cs_nope") is False
    assert fake_db.subscriptions.docs == []


# ---------------------------------------------------------------- routes

SECRET = "whsec_test"


def _signed(payload: bytes, secret: str = SECRET) -> str:
    ts = str(int(time.time()))
    sig = hmac.new(secret.encode(), f"{ts}.{payload.decode()}".encode(), hashlib.sha256).hexdigest()
    return f"t={ts},v1={sig}"


def _paid_event(session_id: str) -> bytes:
    return json.dumps({
        "id": "evt_1",
        "object": "event",
        "type": "checkout.session.completed",
        "data": {"object": {"id": session_id, "object": "checkout.session", "payment_status": "paid"}},
    }).encode()


@pytest.fixture
def client(fake_db, monkeypatch):
    monkeypatch.setattr(payments_routes, "STRIPE_WEBHOOK_SECRET", SECRET)
    monkeypatch.setattr(payments_routes, "STRIPE_API_KEY", "sk_test")
    monkeypatch.setattr(payments_routes, "PAYMENTS_ENABLED", True)
    app = FastAPI()
    app.include_router(payments_routes.router)
    app.dependency_overrides[get_current_user] = lambda: {"id": "mallory"}
    return TestClient(app)


def test_webhook_rejects_unsigned_event(client, fake_db):
    res = client.post("/webhook/stripe", content=_paid_event("cs_1"))
    assert res.status_code == 400
    assert fake_db.subscriptions.docs == []


def test_webhook_rejects_wrong_secret(client, fake_db):
    body = _paid_event("cs_1")
    res = client.post("/webhook/stripe", content=body, headers={"Stripe-Signature": _signed(body, "whsec_other")})
    assert res.status_code == 400
    assert fake_db.subscriptions.docs == []


def test_webhook_disabled_without_secret(client, monkeypatch):
    monkeypatch.setattr(payments_routes, "STRIPE_WEBHOOK_SECRET", "")
    assert client.post("/webhook/stripe", content=_paid_event("cs_1")).status_code == 503


def test_demo_mode_blocks_checkout_status_and_webhook(client, fake_db, monkeypatch):
    # Payments are off by default: nothing can grant premium.
    monkeypatch.setattr(payments_routes, "PAYMENTS_ENABLED", False)
    body = _paid_event("cs_1")
    assert client.post("/payments/checkout", json={"plan": "premium_monthly", "origin_url": "https://x"}).status_code == 503
    assert client.get("/payments/status/cs_1").status_code == 503
    assert client.post("/webhook/stripe", content=body, headers={"Stripe-Signature": _signed(body)}).status_code == 503
    assert fake_db.subscriptions.docs == []


def test_webhook_accepts_signed_event(client, fake_db):
    body = _paid_event("cs_1")
    res = client.post("/webhook/stripe", content=body, headers={"Stripe-Signature": _signed(body)})
    assert res.status_code == 200
    assert fake_db.subscriptions.docs[0]["user_id"] == "alice"


def test_status_hides_other_users_payments(client, fake_db):
    # mallory polls alice's checkout: must not see it or get premium from it.
    assert client.get("/payments/status/cs_1").status_code == 404
    assert fake_db.subscriptions.docs == []
