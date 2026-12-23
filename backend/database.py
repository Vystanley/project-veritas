"""MongoDB client, database handle and index setup."""

import logging

from motor.motor_asyncio import AsyncIOMotorClient

from config import DB_NAME, MONGO_URL

logger = logging.getLogger(__name__)

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]


async def ensure_indexes() -> None:
    """Create the indexes the app relies on. Idempotent; safe on every boot."""
    specs = [
        # One referral per referred user; makes /referral/apply race-free.
        (db.referral_log, "referred_user_id", {"unique": True, "name": "referral_once"}),
        (db.payment_transactions, "session_id", {"unique": True, "name": "payment_session"}),
        (db.users, "email", {"name": "users_email"}),
        (db.users, "id", {"unique": True, "name": "users_id"}),
        # Mongo deletes these documents when their "expires_at" passes.
        (db.deleted_accounts, "expires_at", {"expireAfterSeconds": 0, "name": "deleted_accounts_ttl"}),
        (db.scan_budget, "expires_at", {"expireAfterSeconds": 0, "name": "scan_budget_ttl"}),
    ]
    for collection, key, options in specs:
        try:
            await collection.create_index(key, **options)
        except Exception as exc:  # e.g. existing duplicates block a unique index
            logger.warning("Index %s on %s not created: %s", options["name"], collection.name, exc)
