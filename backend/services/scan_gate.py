"""Bounds what scans can cost: how many run at once and how many start per day.

Per-IP limits stop one visitor; these stop many addresses acting together.
Both checks happen before any paid model call.
"""

import os
import uuid
from datetime import datetime, timedelta, timezone
from time import monotonic

from fastapi import HTTPException
from pymongo import ReturnDocument

from database import db

# The free Render instance has 512 MB: more parallel ffmpeg pipelines than
# this get it killed, which also resets the in-memory rate limits.
MAX_CONCURRENT_SCANS = int(os.environ.get("MAX_CONCURRENT_SCANS", "2"))

# Longest a scan may run. A slot older than this (plus slack) belongs to a
# request that died before its background task started, so it is reclaimed.
SCAN_TIMEOUT_SECONDS = 10 * 60
_SLOT_SECONDS = SCAN_TIMEOUT_SECONDS + 120

# Scans started per UTC day. The pools are separate so that using up the public
# demo doesn't lock out people with an account, and the other way round.
DAILY_TOTALS = {
    "demo": int(os.environ.get("DEMO_DAILY_TOTAL", "60")),
    "accounts": int(os.environ.get("ACCOUNT_DAILY_TOTAL", "60")),
}

_slots: dict[str, tuple[float, str]] = {}  # token -> (started, owner)


def _busy() -> bool:
    now = monotonic()
    for token, (started, _) in list(_slots.items()):
        if now - started > _SLOT_SECONDS:
            del _slots[token]
    return len(_slots) >= MAX_CONCURRENT_SCANS


async def require_capacity() -> None:
    """Route dependency: runs before the per-IP limit, so "busy" costs no scan."""
    if _busy():
        raise HTTPException(status_code=503, detail="Veritas is busy with other videos. Try again in a minute.")


def reserve(owner: str = "") -> str:
    """Take a slot without awaiting, so parallel requests can't share one check."""
    if owner and any(o == owner for _, o in _slots.values()):
        raise HTTPException(status_code=429, detail="A scan is already running. Wait for it to finish.")
    if _busy():
        raise HTTPException(status_code=503, detail="Veritas is busy with other videos. Try again in a minute.")
    token = uuid.uuid4().hex
    _slots[token] = (monotonic(), owner)
    return token


def release(token: str) -> None:
    _slots.pop(token, None)


async def spend_daily_budget(pool: str) -> None:
    """Count one scan against today's total. Stored in Mongo to survive restarts."""
    now = datetime.now(timezone.utc)
    doc = await db.scan_budget.find_one_and_update(
        {"_id": f"{pool}:{now.date().isoformat()}"},
        {"$inc": {"scans": 1}, "$setOnInsert": {"expires_at": now + timedelta(days=2)}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    if doc["scans"] > DAILY_TOTALS[pool]:
        raise HTTPException(
            status_code=429,
            detail="Veritas has hit its daily limit for everyone. Please try again tomorrow.",
        )
