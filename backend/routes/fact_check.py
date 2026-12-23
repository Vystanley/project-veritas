"""Fact-check job submission and status polling."""

import asyncio
import hashlib
import hmac
import logging
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from auth import get_current_user
from config import JWT_SECRET, MAX_VIDEO_SECONDS_AUTHED, MAX_VIDEO_SECONDS_DEMO
from jobs import cleanup_old_jobs, count_active_jobs, create_job, get_job, keep_alive
from models import FactCheckRequest
from rate_limit import client_ip, limiter
from services import scan_gate
from services.budget import check_credits
from services.fact_check import process_fact_check_background
from services.subscription import check_scan_limit
from services.video import get_remote_video_duration

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/fact-check")


DEMO_USER_PREFIX = "demo-"

# At most 3 scans a day from one IP address, counted across the public demo
# and signed-in scans together: one bucket, so new accounts don't add more.
SCANS_PER_IP_PER_DAY = 3
scans_per_ip = limiter.shared_limit(
    f"{SCANS_PER_IP_PER_DAY}/day",
    scope="scans-per-ip",
    error_message=(
        f"You've used today's {SCANS_PER_IP_PER_DAY} free checks. "
        "The limit resets in 24 hours."
    ),
)


def _status_payload(job) -> dict:
    """Public view of a job for the polling endpoints."""
    if job.is_orphaned:
        return {
            "job_id": job.job_id,
            "status": "failed",
            "progress": job.progress,
            "progress_message": job.progress_message,
            "error": "The server restarted during this check. Please run it again.",
        }
    payload = {
        "job_id": job.job_id,
        "status": job.status,
        "progress": job.progress,
        "progress_message": job.progress_message,
    }
    if job.status == "completed" and job.result:
        payload["result"] = job.result
    if job.status == "failed" and job.error:
        payload["error"] = job.error
    return payload


def _format_mmss(seconds: float) -> str:
    """Render seconds as M:SS for friendly error messages."""
    total = int(seconds)
    return f"{total // 60}:{total % 60:02d}"


async def _enforce_duration_limit(
    video_url: str, max_seconds: int, require_known_duration: bool = False,
) -> None:
    """Raise HTTPException if the target video is longer than `max_seconds`.

    If `require_known_duration` is True (used for the public demo endpoint),
    we also reject videos whose duration we can't determine — that usually
    means yt-dlp couldn't reach the video at all (private, region-locked,
    login wall, or datacenter IP block), and failing early with a clear
    message beats failing later with a generic one.
    """
    duration = await get_remote_video_duration(video_url)

    if duration is None:
        if require_known_duration:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Couldn't read this video. YouTube often blocks our free demo "
                    "server, so YouTube links are unreliable here. TikTok, Instagram, "
                    "and X links work much better. Try one of those instead."
                ),
            )
        return  # authed path: fall through and let the downloader try

    if duration > max_seconds:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Video is {_format_mmss(duration)} long. "
                f"Veritas only analyzes videos up to {_format_mmss(max_seconds)}."
            ),
        )


def _demo_user_id(request: Request) -> str:
    """Derive a stable synthetic user id from the caller's IP.

    Lets us scope demo jobs per-visitor without storing the IP. Keyed, because
    a plain hash of an IPv4 address can be reversed by trying all of them.
    """
    digest = hmac.new(JWT_SECRET.encode(), b"demo-ip:" + client_ip(request).encode(), hashlib.sha256)
    return f"{DEMO_USER_PREFIX}{digest.hexdigest()[:16]}"


async def _run_scan(job, slot: str) -> None:
    """Run the pipeline within its time limit and always give the slot back."""
    heartbeat = asyncio.create_task(keep_alive(job.job_id))
    try:
        await asyncio.wait_for(process_fact_check_background(job), scan_gate.SCAN_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        logger.warning("Scan %s stopped at the time limit", job.job_id)
        job.status = "failed"
        job.error = "The analysis took too long. Please try a shorter video."
        await job.save()
    finally:
        heartbeat.cancel()
        scan_gate.release(slot)


async def _start_scan(video_url: str, user_id: str, pool: str, background_tasks: BackgroundTasks) -> JSONResponse:
    """Everything between "request accepted" and "job running", for both routes."""
    demo = pool == "demo"
    slot = scan_gate.reserve(owner="" if demo else user_id)
    try:
        check_credits()
        if not demo:
            await check_scan_limit(user_id)
            # Also covers a scan started by another process or before a restart.
            if await count_active_jobs(user_id):
                raise HTTPException(status_code=429, detail="A scan is already running. Wait for it to finish.")
        await _enforce_duration_limit(
            video_url,
            MAX_VIDEO_SECONDS_DEMO if demo else MAX_VIDEO_SECONDS_AUTHED,
            require_known_duration=demo,
        )
        # Last, so links that can't be read don't use up everyone's daily total.
        await scan_gate.spend_daily_budget(pool)
        await cleanup_old_jobs()
        job = await create_job(str(uuid.uuid4()), video_url, user_id)
    except BaseException:
        scan_gate.release(slot)
        raise

    background_tasks.add_task(_run_scan, job, slot)
    return JSONResponse(status_code=202, content={
        "job_id": job.job_id,
        "status": "pending",
        "message": "Analysis started",
    })


@router.post("", dependencies=[Depends(scan_gate.require_capacity)])
# Accounts are free to make, so the per-account quota alone doesn't bound cost.
@scans_per_ip
async def fact_check(
    data: FactCheckRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    user=Depends(get_current_user),
):
    """Submit a fact-check job. Returns a job_id immediately; process runs in background."""
    logger.info(f"Fact-check requested for URL: {data.video_url}")
    return await _start_scan(data.video_url, user["id"], "accounts", background_tasks)


@router.get("/{job_id}/status")
async def fact_check_status(job_id: str, user=Depends(get_current_user)):
    """Poll for fact-check job progress and results."""
    job = await get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired")
    if job.user_id != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized to view this job")

    return _status_payload(job)


# ----------------------------------------------------------------------------
# Public demo endpoints — no auth required, strict per-IP rate limits.
# These power the public web demo so visitors can try
# the product without creating an account.
# ----------------------------------------------------------------------------

@router.post("/demo", dependencies=[Depends(scan_gate.require_capacity)])
@scans_per_ip
async def fact_check_demo(
    data: FactCheckRequest,
    background_tasks: BackgroundTasks,
    request: Request,
):
    """Anonymous fact-check. Shares the 3-per-IP-per-day limit with signed-in scans."""
    logger.info(f"Demo fact-check requested for URL: {data.video_url}")
    return await _start_scan(data.video_url, _demo_user_id(request), "demo", background_tasks)


@router.get("/demo/{job_id}/status")
@limiter.limit("120/minute")   # polling is frequent; this is per-IP
async def fact_check_demo_status(job_id: str, request: Request):
    """Public status polling for demo jobs only."""
    job = await get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired")
    if not job.user_id.startswith(DEMO_USER_PREFIX):
        # Don't leak authenticated jobs through the public endpoint.
        raise HTTPException(status_code=403, detail="Not a demo job")

    return _status_payload(job)
