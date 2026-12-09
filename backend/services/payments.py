"""Turning a paid Stripe checkout into a premium subscription.

Both the webhook and the client's /payments/status poll can report the same
payment. ``fulfil_paid_session`` is idempotent: the transaction is flipped to
"paid" with a single conditional update, so only the first caller extends
the subscription.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from config import PLANS
from database import db

logger = logging.getLogger(__name__)

PREMIUM_PLANS = ("premium_monthly", "premium_annual")


def _parse(ts: Any) -> Optional[datetime]:
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    if isinstance(ts, str):
        try:
            parsed = datetime.fromisoformat(ts)
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def new_expiry(current: Optional[dict], days: int, now: datetime) -> datetime:
    """Paying while premium is still active extends it instead of resetting it."""
    start = now
    if current and current.get("plan") in PREMIUM_PLANS:
        expires = _parse(current.get("expires_at"))
        if expires and expires > now:
            start = expires
    return start + timedelta(days=days)


async def fulfil_paid_session(session_id: str) -> bool:
    """Mark the transaction paid and grant premium. Returns True if this call did it."""
    now = datetime.now(timezone.utc)
    tx = await db.payment_transactions.find_one_and_update(
        {"session_id": session_id, "payment_status": {"$ne": "paid"}},
        {"$set": {"payment_status": "paid", "status": "complete", "completed_at": now.isoformat()}},
        projection={"_id": 0},
    )
    if not tx:
        return False  # unknown session, or already fulfilled by another request

    plan = PLANS.get(tx.get("plan", ""))
    if not plan:
        logger.error("Paid session %s has unknown plan %r", session_id, tx.get("plan"))
        return False

    current = await db.subscriptions.find_one({"user_id": tx["user_id"]}, {"_id": 0})
    expires = new_expiry(current, plan["days"], now)
    await db.subscriptions.update_one(
        {"user_id": tx["user_id"]},
        {"$set": {"plan": tx["plan"], "started_at": now.isoformat(), "expires_at": expires.isoformat()}},
        upsert=True,
    )
    logger.info("Premium %s granted to %s until %s", tx["plan"], tx["user_id"], expires.date())
    return True
