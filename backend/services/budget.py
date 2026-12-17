"""Stop a scan on provider credit exhaustion. This module cannot purchase credits."""

import logging
from time import monotonic

from fastapi import HTTPException

logger = logging.getLogger(__name__)
_paused_until = 0.0


class OutOfCredits(HTTPException):
    def __init__(self):
        super().__init__(503, "Veritas is temporarily out of analysis credits. No verdict was generated.")


def check_credits():
    # Short, per-worker cooldown only after an explicit billing error.
    if monotonic() < _paused_until:
        raise OutOfCredits()


async def complete(client, stage, **kwargs):
    global _paused_until
    check_credits()
    try:
        result = await client.messages.create(**kwargs)
    except Exception as exc:
        status = getattr(exc, "status_code", None)
        message = str(exc).lower()
        if status == 402 or (status in (400, 403, 429) and any(
            term in message for term in ("credit balance", "insufficient credits", "out of credits")
        )):
            _paused_until = monotonic() + 60
            logger.warning("Analysis credits unavailable at stage %s", stage)
            raise OutOfCredits() from exc
        raise
    usage = getattr(result, "usage", None)
    if usage is not None:
        logger.info("Claude stage=%s model=%s input_tokens=%s output_tokens=%s",
                    stage, kwargs["model"], getattr(usage, "input_tokens", None),
                    getattr(usage, "output_tokens", None))
    return result
