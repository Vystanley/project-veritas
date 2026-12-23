"""Video / audio / subtitle processing pipeline (download, transcribe, extract frames)."""

import asyncio
import json
import logging
import os
import re
import shutil
import signal
import subprocess
from typing import List, Optional

import speech_recognition as sr
from fastapi import HTTPException

from config import FFMPEG_PATH, FFPROBE_PATH, YT_DLP_PATH

logger = logging.getLogger(__name__)

# Every yt-dlp call gets these. The URL comes from the user: "--" stops it from
# being read as an option (a "URL" like "--exec=..." would otherwise be one).
#
# The extractor list must name the allowed sites, not just exclude "generic":
# a tweet's link or facebook.com/flx/warn hands its target to any extractor
# that matches, and some (e.g. Mediasite) match every host, which would let a
# caller send this server to an address of their choice. The two redirect
# helpers are off because they contact the target themselves.
YT_DLP_SAFE_ARGS = (
    "--use-extractors",
    r"youtube.*,.*tiktok.*,instagram.*,facebook.*,twitter.*,linkedin.*,"
    r"-facebookredirecturl,-twitter:shortener",
    "--ignore-config",
)

# Longest subtitle text we parse; ten minutes of speech is well under this.
MAX_SUBTITLE_CHARS = 300_000

# Five minutes, the longest video the public demo accepts.
MAX_TRANSCRIBE_SECONDS = 300


# yt-dlp and ffmpeg run at a lower priority than the server itself, so on
# Render's small CPU a scan can't keep it from answering visitors and health
# checks. Render restarts a server that stays silent for a minute.
_LOW_PRIORITY = [shutil.which("nice"), "-n", "10"] if os.name == "posix" and shutil.which("nice") else []


async def _run_subprocess(cmd: list, timeout: int = 120):
    """Run a subprocess off the event loop (works on Windows under uvicorn --reload).

    Returns (returncode, stdout_bytes, stderr_bytes). Raises subprocess.TimeoutExpired
    on timeout so callers can handle it.
    """
    def _run():
        # Own process group: yt-dlp starts ffmpeg as a child, and killing only
        # yt-dlp would leave that ffmpeg downloading with nothing to stop it.
        posix = os.name == "posix"
        with subprocess.Popen(
            [*_LOW_PRIORITY, *cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=posix,
        ) as proc:
            try:
                stdout, stderr = proc.communicate(timeout=timeout)
            except BaseException:
                if posix:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                else:
                    proc.kill()
                proc.communicate()
                raise
            return proc.returncode, stdout, stderr
    return await asyncio.to_thread(_run)


def ensure_ffmpeg():
    """Check and install ffmpeg if missing."""
    global FFMPEG_PATH, FFPROBE_PATH  # noqa: PLW0603
    if not shutil.which("ffmpeg"):
        logger.warning("ffmpeg not found, attempting install...")
        subprocess.run(["apt-get", "install", "-y", "ffmpeg"], capture_output=True, timeout=120)
        FFMPEG_PATH = shutil.which("ffmpeg") or "/usr/bin/ffmpeg"
        FFPROBE_PATH = shutil.which("ffprobe") or "/usr/bin/ffprobe"


async def download_video(video_url: str, temp_dir: str) -> Optional[str]:
    """Download video as MP4 using yt-dlp with retry. Returns path or None if download fails."""
    ensure_ffmpeg()
    video_path = os.path.join(temp_dir, "video.mp4")

    # TikTok lists every format with AAC audio, but its HEVC ("bytevc1")
    # files often have no audio track at all, which left nothing to
    # transcribe. H.264 files keep the audio, so ask for those first and
    # check the result; the second strategy merges separate streams.
    strategies = [
        ["-f", "b[vcodec^=h264]/b[vcodec^=avc]/b[ext=mp4]/b", "--merge-output-format", "mp4"],
        # YouTube usually ends up here. 480p keeps a few minutes of video under
        # the size limit; without it yt-dlp picks 1080p and gives up.
        ["-f", "bv*+ba/b", "-S", "vcodec:h264,res:480", "--merge-output-format", "mp4"],
    ]

    for i, extra_args in enumerate(strategies):
        if i > 0:
            for f in os.listdir(temp_dir):
                fp = os.path.join(temp_dir, f)
                if os.path.isfile(fp):
                    os.remove(fp)

        cmd = [YT_DLP_PATH]
        # Only pass --ffmpeg-location if we found a REAL ffmpeg install (not the WinGet shim folder).
        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin:
            ffmpeg_dir = os.path.dirname(ffmpeg_bin)
            ffprobe_in_same_dir = os.path.exists(os.path.join(ffmpeg_dir, "ffprobe.exe")) or \
                                  os.path.exists(os.path.join(ffmpeg_dir, "ffprobe"))
            if ffprobe_in_same_dir:
                cmd += ["--ffmpeg-location", ffmpeg_dir]
            # else: rely on PATH — yt-dlp will find ffmpeg/ffprobe on its own
        cmd += [
            "--no-playlist",
            "--max-filesize", "25m",
            "--match-filters", "!is_live",
            "--socket-timeout", "30",
            *extra_args,
            "-o", video_path,
            *YT_DLP_SAFE_ARGS,
            "--", video_url,
        ]
        logger.info(f"yt-dlp strategy {i+1} running: {' '.join(cmd)}")
        try:
            returncode, stdout, stderr = await _run_subprocess(cmd, timeout=60)
        except subprocess.TimeoutExpired:
            logger.warning(f"Video download timed out (strategy {i+1})")
            continue
        except Exception as e:
            logger.error(f"yt-dlp strategy {i+1} spawn error: {type(e).__name__}: {e}")
            continue

        if returncode != 0:
            error_msg = stderr.decode(errors="replace") if stderr else "Unknown error"
            logger.warning(f"yt-dlp strategy {i+1} failed (rc={returncode}): {error_msg[:800]}")
            continue

        if not os.path.exists(video_path):
            for f in os.listdir(temp_dir):
                if f.startswith("video") and any(f.endswith(ext) for ext in [".mp4", ".webm", ".mkv"]):
                    video_path = os.path.join(temp_dir, f)
                    break
        if not os.path.exists(video_path):
            for f in os.listdir(temp_dir):
                full = os.path.join(temp_dir, f)
                if os.path.isfile(full) and os.path.getsize(full) > 10000:
                    video_path = full
                    break

        if os.path.exists(video_path):
            logger.info(f"Video downloaded (strategy {i+1}): {video_path} ({os.path.getsize(video_path)} bytes)")
            if i < len(strategies) - 1 and not await has_audio_stream(video_path):
                logger.warning(f"Strategy {i+1} gave a file without audio; trying the next one")
                video_path = os.path.join(temp_dir, "video.mp4")
                continue
            return video_path

    return None


async def has_audio_stream(video_path: str) -> bool:
    """True if ffprobe finds an audio stream (or can't tell)."""
    cmd = [FFPROBE_PATH, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", video_path]
    try:
        rc, stdout, _ = await _run_subprocess(cmd, timeout=15)
    except Exception:
        return True  # unknown: don't throw away a usable video
    return rc != 0 or bool(stdout.strip())


def read_post_context(temp_dir: str) -> str:
    """Keep the publisher's framing separate from speech and independent evidence."""
    try:
        with open(os.path.join(temp_dir, "post.json"), encoding="utf-8") as stream:
            post = json.loads(stream.readline(65536))
    except (OSError, ValueError):
        return ""
    if not isinstance(post, dict):
        return ""
    parts = []
    for key in ("title", "description"):
        value = post.get(key)
        if isinstance(value, str):
            text = " ".join(re.sub(r"https?://\S+", "", value).split())[:350]
            if text and text not in parts:
                parts.append(text)
    return " | ".join(parts)[:420]


async def download_subtitles(video_url: str, temp_dir: str) -> Optional[str]:
    """Try to download subtitles/captions from the video.

    Creator captions count as well as automatic ones: TikTok serves its
    captions as regular subtitles in "eng-US", which "--write-auto-sub
    --sub-lang en" never matched.
    """
    sub_path = os.path.join(temp_dir, "subs")
    cmd = [
        YT_DLP_PATH,
        # Capture the public title and caption in the same metadata request.
        "--print-to-file", "%(.{title,description})j", os.path.join(temp_dir, "post.json"),
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs", "en.*,eng.*",
        "--skip-download",
        "--no-playlist",
        "-o", sub_path,
        *YT_DLP_SAFE_ARGS,
        "--", video_url,
    ]
    try:
        await _run_subprocess(cmd, timeout=60)
    except subprocess.TimeoutExpired:
        return None
    except Exception as e:
        logger.warning(f"Subtitle subprocess error: {e}")
        return None

    # YouTube's "en-orig" is the spoken-language track; "en" may be a translation.
    sub_files = sorted(
        (f for f in os.listdir(temp_dir) if f.endswith((".vtt", ".srt"))),
        key=lambda f: ("orig" not in f, f),
    )
    for f in sub_files:
        vtt_path = os.path.join(temp_dir, f)
        with open(vtt_path, "r", encoding="utf-8", errors="replace") as fh:
            content = fh.read(MAX_SUBTITLE_CHARS)
        lines = []
        for line in content.split("\n"):
            line = line.strip()
            if not line or line.startswith("WEBVTT") or line.startswith("Kind:") or line.startswith("Language:"):
                continue
            if "-->" in line:
                continue
            clean = re.sub(r"<[^<>]*>", "", line)
            clean = clean.replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
            if clean.strip():
                lines.append(clean.strip())
        deduped = []
        for l in lines:
            if not deduped or l != deduped[-1]:
                deduped.append(l)
        transcript = " ".join(deduped)
        if len(transcript) > 10:
            logger.info(f"Subtitles extracted: {len(transcript)} chars")
            return transcript
    return None


async def get_remote_video_duration(video_url: str) -> Optional[float]:
    """Fetch duration in seconds from the URL's metadata without downloading the video.

    Uses `yt-dlp --dump-json --skip-download` which is quick (~1-3s) and lets us
    reject videos that are too long BEFORE paying the download + analysis cost.
    Returns None if yt-dlp can't determine the duration — callers should treat
    that as "unknown, let it through" rather than blocking.
    """
    cmd = [
        YT_DLP_PATH,
        "--dump-json",
        "--skip-download",
        "--no-playlist",
        "--socket-timeout", "20",
        *YT_DLP_SAFE_ARGS,
        "--", video_url,
    ]
    try:
        returncode, stdout, stderr = await _run_subprocess(cmd, timeout=30)
    except subprocess.TimeoutExpired:
        logger.warning("Duration probe timed out; allowing request through.")
        return None
    except Exception as e:
        logger.warning(f"Duration probe spawn error: {e}")
        return None

    if returncode != 0:
        logger.info(f"Duration probe returned rc={returncode}; proceeding without limit check.")
        return None

    try:
        info = json.loads(stdout.decode(errors="replace"))
    except Exception as e:
        logger.warning(f"Duration probe JSON parse failed: {e}")
        return None

    if info.get("is_live"):
        raise HTTPException(status_code=400, detail="This is a live stream. Veritas can only check finished videos.")

    duration = info.get("duration")
    if isinstance(duration, (int, float)) and duration > 0:
        return float(duration)
    return None


async def _probe_duration(video_path: str) -> Optional[float]:
    """Return video duration in seconds, or None if ffprobe fails."""
    cmd = [
        FFPROBE_PATH, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", video_path,
    ]
    try:
        rc, stdout, _ = await _run_subprocess(cmd, timeout=15)
        if rc == 0 and stdout:
            return float(stdout.decode().strip())
    except Exception as e:
        logger.warning(f"ffprobe failed: {e}")
    return None


async def extract_frames(video_path: str, temp_dir: str, num_frames: int = 5) -> List[str]:
    """Extract evenly-spaced frames across the entire video (not just the first seconds).

    Uses ffprobe to get duration, then samples num_frames points uniformly.
    Falls back to the old fps=1 method if probing fails.
    """
    frames_dir = os.path.join(temp_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    duration = await _probe_duration(video_path)

    if duration and duration > 1.0:
        # Sample `num_frames` timestamps evenly across the video, skipping the very first/last
        # tenth (titles/end cards often distort).
        start = duration * 0.05
        end = duration * 0.95
        step = (end - start) / max(num_frames - 1, 1)
        timestamps = [start + i * step for i in range(num_frames)]

        for idx, ts in enumerate(timestamps):
            out = os.path.join(frames_dir, f"frame_{idx:03d}.jpg")
            cmd = [
                # One thread: each extra one keeps its own full-size frames in memory.
                FFMPEG_PATH, "-threads", "1", "-ss", f"{ts:.3f}", "-i", video_path,
                "-frames:v", "1", "-vf", "scale=512:-1",
                "-q:v", "4", out, "-y",
            ]
            try:
                await _run_subprocess(cmd, timeout=15)
            except Exception as e:
                logger.warning(f"Frame extraction at {ts:.1f}s failed: {e}")
    else:
        # Fallback: first N seconds
        cmd = [
            FFMPEG_PATH, "-threads", "1", "-i", video_path,
            "-vf", "fps=1,scale=768:-1",
            "-frames:v", str(num_frames),
            "-q:v", "4",
            os.path.join(frames_dir, "frame_%03d.jpg"),
            "-y",
        ]
        await _run_subprocess(cmd, timeout=30)

    return sorted(
        [os.path.join(frames_dir, f) for f in os.listdir(frames_dir) if f.endswith(".jpg")]
    )


async def extract_audio(video_path: str, temp_dir: str) -> List[str]:
    """Extract the speech track as 16 kHz mono WAV chunks, ready for STT.

    Everything heavy happens in this one ffmpeg call. Doing it in Python froze
    the server for minutes on Render's small CPU, long enough to be restarted.
    """
    chunks_dir = os.path.join(temp_dir, "audio")
    os.makedirs(chunks_dir, exist_ok=True)
    cmd = [
        FFMPEG_PATH, "-i", video_path, "-vn",
        "-t", str(MAX_TRANSCRIBE_SECONDS),
        "-ar", "16000", "-ac", "1",
        # Lift speech out of background music.
        "-af", "acompressor=threshold=-20dB:ratio=4:attack=5:release=50:makeup=3",
        # Google's free STT accepts at most about 60 s per request.
        "-f", "segment", "-segment_time", "55",
        os.path.join(chunks_dir, "chunk_%02d.wav"), "-y",
    ]
    await _run_subprocess(cmd, timeout=60)
    chunks = sorted(os.path.join(chunks_dir, f) for f in os.listdir(chunks_dir))
    if not chunks or os.path.getsize(chunks[0]) < 1000:
        raise HTTPException(status_code=400, detail="Could not extract audio from video")
    return chunks


def _recognize(chunk_path: str) -> str:
    """Send one chunk to Google STT. Blocking, so call it in a thread."""
    recognizer = sr.Recognizer()
    recognizer.operation_timeout = 30  # the default waits forever
    name = os.path.basename(chunk_path)
    try:
        with sr.AudioFile(chunk_path) as source:
            text = recognizer.recognize_google(recognizer.record(source))
        logger.info(f"{name} transcribed: {len(text)} chars")
        return text
    except sr.UnknownValueError:
        logger.warning(f"{name}: could not understand audio")
    except (sr.RequestError, OSError) as e:
        logger.warning(f"{name}: Google STT request error: {e}")
    return ""


async def transcribe_audio(chunks: List[str]) -> str:
    """Transcribe audio using Google Speech Recognition (free, no API key required)."""
    limit = asyncio.Semaphore(3)

    async def recognize(chunk_path: str) -> str:
        async with limit:
            return await asyncio.to_thread(_recognize, chunk_path)

    transcript = " ".join(filter(None, await asyncio.gather(*map(recognize, chunks))))
    if len(transcript) <= 10:
        raise HTTPException(status_code=500, detail="No speech detected in audio")
    logger.info(f"Full transcript: {len(transcript)} chars")
    return transcript
