"""Stripe checkout, status, and webhook routes."""

import logging
import uuid
from datetime import datetime, timezone

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from auth import get_current_user
from config import PAYMENTS_ENABLED, PLANS, STRIPE_API_KEY, STRIPE_WEBHOOK_SECRET
from database import db
from models import CheckoutRequest
from services.payments import fulfil_paid_session

logger = logging.getLogger(__name__)
router = APIRouter()

# Configure the stripe SDK once at module level.
stripe.api_key = STRIPE_API_KEY


def _require_stripe() -> None:
    if not PAYMENTS_ENABLED:
        raise HTTPException(status_code=503, detail="Payments are turned off in this demo")
    if not STRIPE_API_KEY:
        raise HTTPException(status_code=503, detail="Payments are not configured on this server")


@router.post("/payments/checkout")
async def create_checkout(data: CheckoutRequest, user=Depends(get_current_user)):
    _require_stripe()
    plan = PLANS.get(data.plan)
    if not plan:
        raise HTTPException(status_code=400, detail="Invalid plan")
    origin = data.origin_url.rstrip("/")

    # The Stripe SDK is synchronous; keep it off the event loop.
    session = await run_in_threadpool(
        stripe.checkout.Session.create,
        mode="payment",
        line_items=[{
            "price_data": {
                "currency": plan["currency"],
                "unit_amount": round(plan["amount"] * 100),  # Stripe uses cents
                "product_data": {"name": plan["label"]},
            },
            "quantity": 1,
        }],
        success_url=f"{origin}/payment-success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{origin}/home",
        metadata={"user_id": user["id"], "plan": data.plan},
    )

    await db.payment_transactions.insert_one({
        "id": str(uuid.uuid4()),
        "session_id": session.id,
        "user_id": user["id"],
        "plan": data.plan,
        "amount": float(plan["amount"]),
        "currency": plan["currency"],
        "payment_status": "pending",
        "status": "initiated",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"url": session.url, "session_id": session.id}


@router.get("/payments/status/{session_id}")
async def get_payment_status(session_id: str, user=Depends(get_current_user)):
    _require_stripe()
    tx = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    # Only the user who started the checkout may confirm it.
    if not tx or tx.get("user_id") != user["id"]:
        raise HTTPException(status_code=404, detail="Payment not found")

    try:
        session = await run_in_threadpool(stripe.checkout.Session.retrieve, session_id)
    except stripe.StripeError:
        logger.exception("Stripe lookup failed for %s", session_id)
        raise HTTPException(status_code=502, detail="Could not check payment status")

    if session.payment_status == "paid":
        await fulfil_paid_session(session_id)

    return {
        "status": session.status,
        "payment_status": session.payment_status,  # "paid", "unpaid", "no_payment_required"
        "amount_total": session.amount_total,
        "currency": session.currency,
    }


@router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    # Without signature verification anyone could post a fake "paid" event
    # for their own unpaid checkout and get premium for free.
    if not PAYMENTS_ENABLED or not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="Webhook is not configured")

    payload = await request.body()
    signature = request.headers.get("Stripe-Signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, signature, STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    if event.type == "checkout.session.completed":
        session = event.data.object
        if session.payment_status == "paid":
            # Errors propagate as 500 so Stripe retries the delivery.
            await fulfil_paid_session(session.id)

    return {"received": True}
