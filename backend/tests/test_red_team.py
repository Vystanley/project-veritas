"""Attacks found in the December 2026 red-team pass, kept as regression tests."""

import asyncio
import logging
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import yt_dlp
from fastapi import HTTPException
from fastapi.testclient import TestClient

import jobs
import server
from jobs import FactCheckJob
from rate_limit import _bucket, limiter
from routes import auth as auth_routes
from routes import fact_check as fc_routes
from services import content_moderation, scan_gate, video
from services.evidence import UNCITED_CONFIDENCE_CAP, prepare_report
from services.fact_check import combine_speech

VIDEO = {"video_url": "https://www.tiktok.com/@a/video/7123456789012345678"}


@pytest.fixture(autouse=True)
def clean_state():
    limiter.reset()
    scan_gate._slots.clear()
    yield
    limiter.reset()
    scan_gate._slots.clear()


@pytest.fixture
def client():
    return TestClient(server.app)  # no "with": startup would need MongoDB


@pytest.fixture
def submit(monkeypatch, client):
    """POST a demo scan from a given address, with every outside call stubbed."""
    monkeypatch.setattr(fc_routes, "check_credits", lambda: None)
    monkeypatch.setattr(fc_routes, "get_remote_video_duration", AsyncMock(return_value=30.0))
    monkeypatch.setattr(fc_routes, "cleanup_old_jobs", AsyncMock())
    monkeypatch.setattr(fc_routes, "create_job", AsyncMock(
        side_effect=lambda job_id, url, uid: SimpleNamespace(job_id=job_id, user_id=uid)))
    monkeypatch.setattr(fc_routes, "process_fact_check_background", AsyncMock())
    monkeypatch.setattr(scan_gate, "spend_daily_budget", AsyncMock())
    return lambda ip="203.0.113.1": client.post(
        "/api/fact-check/demo", json=VIDEO, headers={"cf-connecting-ip": ip})


# --- SSRF through yt-dlp ---------------------------------------------------

@pytest.fixture(scope="module")
def extractors():
    allowed = video.YT_DLP_SAFE_ARGS[1].split(",")
    return list(yt_dlp.YoutubeDL({"allowed_extractors": allowed, "quiet": True})._ies.values())


@pytest.mark.parametrize("url", [
    "https://www.facebook.com/flx/warn/?u=http%3A%2F%2F127.0.0.1%2FMediasite%2FPlay%2F" + "a" * 32,
    "http://127.0.0.1/Mediasite/Play/" + "a" * 32,  # where a tweet's link would lead
    "https://t.co/abc",
    "https://attacker.example/video.mp4",
])
def test_no_extractor_accepts_other_hosts(extractors, url):
    assert not [ie.IE_NAME for ie in extractors if ie.suitable(url)]


@pytest.mark.parametrize("url", [
    "https://youtu.be/dQw4w9WgXcQ",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    "https://www.tiktok.com/@a/video/7123456789012345678",
    "https://vm.tiktok.com/ZMabc/",
    "https://www.instagram.com/reel/Cabc123/",
    "https://www.facebook.com/reel/123456789",
    "https://x.com/a/status/1234567890123456789",
    "https://www.linkedin.com/posts/a_b-activity-7123456789012345678-abcd",
])
def test_supported_sites_keep_an_extractor(extractors, url):
    assert [ie.IE_NAME for ie in extractors if ie.suitable(url)]


def test_livestream_is_rejected(monkeypatch):
    monkeypatch.setattr(video, "_run_subprocess", AsyncMock(return_value=(0, b'{"is_live": true}', b"")))
    with pytest.raises(HTTPException):
        asyncio.run(video.get_remote_video_duration(VIDEO["video_url"]))


@pytest.mark.skipif(os.name != "posix", reason="process groups are POSIX only")
def test_timeout_kills_grandchildren(tmp_path):
    marker = tmp_path / "alive"
    child = f"import time; time.sleep(2); open({str(marker)!r}, 'w')"
    parent = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"
    with pytest.raises(subprocess.TimeoutExpired):
        asyncio.run(video._run_subprocess([sys.executable, "-c", parent], timeout=1))
    time.sleep(2)
    assert not marker.exists()


def test_hostile_subtitles_do_not_block(monkeypatch, tmp_path):
    (tmp_path / "subs.en.vtt").write_text("<" * 400_000, encoding="utf-8")
    monkeypatch.setattr(video, "_run_subprocess", AsyncMock(return_value=(0, b"", b"")))
    started = time.monotonic()
    asyncio.run(video.download_subtitles(VIDEO["video_url"], str(tmp_path)))
    assert time.monotonic() - started < 2


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_transcription_does_not_freeze_the_server(monkeypatch, tmp_path):
    """Render restarts a server that stops answering health checks."""
    source = tmp_path / "source.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=170", str(source)], check=True)
    monkeypatch.setattr(video, "FFMPEG_PATH", shutil.which("ffmpeg"))
    heard = []

    def slow_google(self, audio):
        time.sleep(0.5)
        heard.append(len(audio.frame_data) / 32_000)
        return "twelve letters"

    monkeypatch.setattr(video.sr.Recognizer, "recognize_google", slow_google)

    async def run():
        longest, running = 0.0, True

        async def heartbeat():
            nonlocal longest
            while running:
                started = time.monotonic()
                await asyncio.sleep(0.01)
                longest = max(longest, time.monotonic() - started)

        beat = asyncio.create_task(heartbeat())
        await video.transcribe_audio(await video.extract_audio(str(source), str(tmp_path)))
        running = False
        await beat
        return longest

    assert asyncio.run(run()) < 0.3
    assert len(heard) == 4 and max(heard) < 60 and sum(heard) == pytest.approx(170, abs=1)


def _job(status, silent_for):
    stamp = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=silent_for)  # as Mongo returns it
    return FactCheckJob.from_doc({"_id": "j", "user_id": "demo-x", "status": status, "progress": 10,
                                  "created_at": stamp, "updated_at": stamp})


@pytest.mark.parametrize("status,silent_for,shown", [
    ("processing", 20, "processing"),
    ("processing", 600, "failed"),
    ("pending", 600, "failed"),
    ("completed", 600, "completed"),
])
def test_scan_cut_off_by_a_restart_is_reported(client, monkeypatch, status, silent_for, shown):
    monkeypatch.setattr(fc_routes, "get_job", AsyncMock(return_value=_job(status, silent_for)))
    assert client.get("/api/fact-check/demo/j/status").json()["status"] == shown


def test_running_scan_reports_in(monkeypatch):
    collection = SimpleNamespace(update_one=AsyncMock())
    monkeypatch.setattr(jobs, "_jobs", collection)
    monkeypatch.setattr(jobs, "HEARTBEAT_SECONDS", 0.01)

    async def slow_scan(job):
        await asyncio.sleep(0.2)

    monkeypatch.setattr(fc_routes, "process_fact_check_background", slow_scan)

    async def run():
        await fc_routes._run_scan(_job("processing", 0), scan_gate.reserve())
        beats = collection.update_one.await_count
        await asyncio.sleep(0.05)
        return beats, collection.update_one.await_count

    during, after = asyncio.run(run())
    assert during >= 3 and after == during


# --- Limits ----------------------------------------------------------------

def test_ipv6_customers_get_one_bucket():
    assert _bucket("2001:db8:1:2::1") == _bucket("2001:db8:1:2:ffff::9")
    assert _bucket("2001:db8:1:2::1") != _bucket("2001:db8:1:3::1")
    assert _bucket("::ffff:203.0.113.7") == _bucket("203.0.113.7") == "203.0.113.7"


def test_ipv6_rotation_does_not_add_scans(submit):
    codes = [submit(f"2001:db8:1:2::{i}").status_code for i in range(1, 5)]
    assert codes == [202, 202, 202, 429]


def test_random_job_ids_share_one_limit(client):
    headers = {"cf-connecting-ip": "203.0.113.9"}
    codes = {client.get(f"/api/fact-check/{i}/status", headers=headers).status_code for i in range(601)}
    assert 429 in codes


def test_busy_server_refuses_without_using_up_the_visitors_scans(submit):
    held = [scan_gate.reserve() for _ in range(scan_gate.MAX_CONCURRENT_SCANS)]
    assert [submit().status_code for _ in range(4)] == [503] * 4
    for token in held:
        scan_gate.release(token)
    assert submit().status_code == 202


def test_slots_come_back_after_success_and_failure(submit, monkeypatch):
    assert submit().status_code == 202
    assert not scan_gate._slots
    monkeypatch.setattr(fc_routes, "get_remote_video_duration", AsyncMock(return_value=None))
    assert submit().status_code == 400
    assert not scan_gate._slots
    scan_gate.spend_daily_budget.assert_awaited_once()  # the unreadable link cost nothing


def test_one_account_cannot_hold_two_slots():
    scan_gate.reserve(owner="u1")
    with pytest.raises(HTTPException) as err:
        scan_gate.reserve(owner="u1")
    assert err.value.status_code == 429


def test_daily_total_stops_scans(monkeypatch):
    budget = SimpleNamespace(find_one_and_update=AsyncMock(
        return_value={"scans": scan_gate.DAILY_TOTALS["accounts"] + 1}))
    monkeypatch.setattr(scan_gate, "db", SimpleNamespace(scan_budget=budget))
    with pytest.raises(HTTPException) as err:
        asyncio.run(scan_gate.spend_daily_budget("accounts"))
    assert err.value.status_code == 429


def test_password_guessing_is_limited_per_account(client, monkeypatch):
    monkeypatch.setattr(auth_routes, "db", SimpleNamespace(users=SimpleNamespace(find_one=AsyncMock(return_value=None))))
    auth_routes._login_failures.storage.reset()
    codes = [client.post("/api/auth/login", json={"email": "victim@example.com", "password": "wrong-guess"},
                         headers={"cf-connecting-ip": f"198.51.100.{i}"}).status_code for i in range(21)]
    auth_routes._login_failures.storage.reset()
    assert codes == [401] * 20 + [429]


# --- Request size ----------------------------------------------------------

def test_large_bodies_are_refused(client):
    big = b'{"email": "' + b"a" * 300_000 + b'"}'
    headers = {"content-type": "application/json", "origin": "http://localhost:5173"}
    assert client.post("/api/auth/login", content=big, headers=headers).status_code == 413
    chunks = (big[i:i + 50_000] for i in range(0, len(big), 50_000))  # no Content-Length
    assert client.post("/api/auth/login", content=chunks, headers=headers).status_code == 413


# --- Trust in the video's author -------------------------------------------

SPOKEN = "the government secretly banned every newspaper last night and arrested thousands of reporters across the country"


def test_captions_cannot_replace_different_audio():
    captions = "Water boils at one hundred degrees Celsius at sea level"
    both = combine_speech(captions, SPOKEN)
    assert SPOKEN in both and captions in both
    assert combine_speech(SPOKEN + ".", SPOKEN) == SPOKEN + "."
    assert combine_speech(captions, None) == captions
    assert combine_speech(None, SPOKEN) == SPOKEN


def test_uncited_verdict_cannot_look_certain():
    report = prepare_report({"main": {"claim": "X", "verdict": "True", "explanation": "", "sources": []},
                             "details": [], "confidence_score": 100, "summary": "s"}, [])
    assert report["confidence_score"] <= UNCITED_CONFIDENCE_CAP


@pytest.mark.parametrize("reply,blocked", [
    ('{"safe": true}', False),
    ('```json\n{"safe": true}\n```', False),
    ('{"safe": false, "reason": "x"}', True),
    ("I can't help with that.", True),
])
def test_moderation_checks_every_frame_and_blocks_on_refusal(monkeypatch, tmp_path, reply, blocked):
    frames = []
    for i in range(5):
        path = tmp_path / f"{i}.jpg"
        path.write_bytes(b"x")
        frames.append(str(path))
    complete = AsyncMock(return_value=SimpleNamespace(content=[SimpleNamespace(text=reply)], stop_reason="end_turn"))
    monkeypatch.setattr(content_moderation, "complete", complete)
    assert bool(asyncio.run(content_moderation.check_content_safety(frames))) is blocked
    sent = complete.await_args.kwargs["messages"][0]["content"]
    assert sum(part["type"] == "image" for part in sent) == 5


def test_provider_keys_stay_out_of_the_logs():
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
