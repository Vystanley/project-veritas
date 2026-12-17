"""Web-augmented transcript fact-checking and background job runner."""

import asyncio
import json
import logging
import re
import shutil
import tempfile
import uuid
from datetime import datetime, timezone

import anthropic
from fastapi import HTTPException

from config import ANTHROPIC_API_KEY
from services.budget import OutOfCredits, complete
from jobs import FactCheckJob
from models import ClaimResult, DeepfakeResult, FactCheckResponse, ReverseImageResult
from services.content_moderation import check_content_safety
from services.evidence import prepare_report, source_host
from services.reasoning import build_messages, format_pool
from services.visual_analysis import analyze_visual_and_deepfake
from services.reverse_image_search import (
    reverse_image_search,
    format_for_llm as format_reverse_image_for_llm,
)
from services.web_search import multi_provider_search
from services.subscription import log_scan
from services.video import (
    download_subtitles,
    download_video,
    extract_audio,
    extract_frames,
    transcribe_audio,
)

logger = logging.getLogger(__name__)

_client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY, max_retries=0)


async def extract_search_queries(transcript: str) -> list:
    """Use LLM to extract 3-5 focused search queries from a video transcript for fact-checking."""
    try:
        response = await complete(
            _client, "queries",
            model="claude-haiku-4-5",
            max_tokens=256,
            system=(
                "You extract search queries from video transcripts. Output ONLY a JSON array of "
                "3-5 short, specific search queries that would help fact-check the claims in the "
                "transcript. Focus on people's names, events, titles, specific facts, and recent "
                "news. Keep each query under 8 words. Output valid JSON array only, no other text."
            ),
            messages=[{
                "role": "user",
                "content": f"Extract search queries for fact-checking this transcript:\n\n{transcript[:800]}",
            }],
        )
        text = response.content[0].text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        queries = json.loads(text)
        if isinstance(queries, list):
            logger.info("Extracted %d search queries", len(queries))
            return [q for q in queries if isinstance(q, str) and len(q) > 3]
        return []
    except OutOfCredits:
        raise
    except Exception as e:
        logger.warning("Search query extraction unavailable (%s)", type(e).__name__)
        words = transcript[:600]
        phrases = set()
        for match in re.findall(r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+", words):
            phrases.add(match)
        for match in re.findall(
            r"(?:secretary of \w+|president \w+|minister \w+|\w+ navy|\w+ army)",
            words,
            re.IGNORECASE,
        ):
            phrases.add(match)
        return list(phrases)[:5] if phrases else [words[:100]]


async def search_web_context(transcript: str) -> tuple[str, list[dict]]:
    """Search the web for current information related to the transcript/visual claims.

    Returns a tuple of (formatted_context_string, structured_sources_list).
    Each structured source has: id (S1, S2...), title, url, description, date.
    This lets the fact-checker cite sources by ID so we can validate URLs aren't fabricated.
    """
    try:
        search_queries = await extract_search_queries(transcript)
        all_results = await multi_provider_search(search_queries)

        if not all_results:
            logger.warning("Web search returned no results for any query (all providers)")
            return "", []

        sources = []
        for r in all_results:
            title = (r.get("title") or "").strip()
            href = (r.get("url") or "").strip()
            body = (r.get("body") or "").strip()
            date = (r.get("date") or "").strip()
            if not source_host(href):
                continue
            sources.append({
                "id": f"S{len(sources) + 1}",
                "title": title or href,
                "url": href,
                "description": body,
                "date": date,
            })
            if len(sources) >= 12:
                break

        web_context = format_pool(sources)

        logger.info(f"Web search returned {len(sources)} unique sources for fact-checking")
        return web_context, sources
    except OutOfCredits:
        raise
    except Exception as e:
        logger.warning(f"Web search failed: {e}")
        return "", []


async def fact_check_transcript(
    transcript: str,
    video_url: str,
    visual_description: str | None = None,
    reverse_image: dict | None = None,
    web_context_override: tuple | None = None,
) -> dict:
    """Analyze transcript + visual content for fact-checking, enhanced with real-time web search."""
    try:
        # Use pre-fetched web context if available, otherwise search now.
        if web_context_override is not None:
            web_context, web_sources = web_context_override
        else:
            search_text = transcript
            if visual_description:
                search_text = f"{transcript}\n\n{visual_description}"
            web_context, web_sources = await search_web_context(search_text)

        reverse_image_block = format_reverse_image_for_llm(reverse_image or {})

        system_message, user_text = build_messages(
            transcript, visual_description, reverse_image_block, web_context,
        )
        response = await complete(
            _client, "verdict",
            model="claude-sonnet-4-6",
            max_tokens=2048,
            system=system_message,
            messages=[{"role": "user", "content": user_text}],
        )
        response_text = response.content[0].text.strip()
        if response_text.startswith("```"):
            lines = response_text.split("\n")
            response_text = "\n".join(lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:])
        parsed = json.loads(response_text)

        return prepare_report(parsed, web_sources)
    except OutOfCredits:
        raise
    except (ValueError, IndexError, AttributeError) as exc:
        logger.warning("Invalid analysis output (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="The analysis returned an incomplete report.") from exc
    except Exception as exc:
        logger.error("Analysis unavailable (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="The analysis service is unavailable.") from exc


async def process_fact_check_background(job: FactCheckJob):
    """Run the entire fact-check pipeline in the background with progress updates."""
    early_web_task = None
    temp_dir = tempfile.mkdtemp()
    try:
        job.status = "processing"
        job.progress = 5
        job.progress_message = "Checking for subtitles..."
        await job.save()

        transcript = None
        deepfake_result = None
        visual_description = None
        reverse_image_data = None

        # --- Try subtitles FIRST (fast metadata fetch, no video download) ---
        try:
            sub_transcript = await download_subtitles(job.video_url, temp_dir)
            if sub_transcript and len(sub_transcript.strip()) >= 10:
                transcript = sub_transcript
                logger.info(f"Got subtitle transcript early: {len(transcript)} chars")
        except Exception as e:
            logger.warning(f"Early subtitle download failed: {e}")

        job.progress = 10
        job.progress_message = "Downloading video..."
        await job.save()

        video_path = None
        try:
            video_path = await download_video(job.video_url, temp_dir)
        except Exception as e:
            logger.exception(f"Video download exception: {type(e).__name__}: {e}")

        if video_path:
            logger.info("Video downloaded — running full analysis pipeline")

            job.progress = 20
            job.progress_message = "Extracting frames & audio..."
            await job.save()

            # Extract frames ONCE and share between deepfake + visual analysis
            try:
                frames = await extract_frames(video_path, temp_dir, num_frames=5)
            except Exception as e:
                logger.warning(f"Frame extraction failed: {e}")
                frames = []

            # --- Content moderation: reject NSFW / violent content early ---
            if frames:
                rejection = await check_content_safety(frames)
                if rejection:
                    job.status = "failed"
                    job.error = rejection
                    await job.save()
                    return

            # Only start billable search work after moderation has accepted the video.
            if transcript:
                early_web_task = asyncio.create_task(search_web_context(transcript))

            async def run_visual_and_deepfake():
                """Combined visual description + deepfake in ONE LLM call."""
                if not frames:
                    return None, None
                try:
                    return await analyze_visual_and_deepfake(frames, job.video_url)
                except OutOfCredits:
                    raise
                except Exception as e:
                    logger.warning(f"Combined visual+deepfake failed: {e}")
                    return None, None

            async def run_transcription():
                # Skip audio transcription if we already have subtitles
                if transcript and len(transcript.strip()) >= 10:
                    logger.info("Skipping audio transcription — already have subtitles")
                    return transcript
                try:
                    audio_path = await extract_audio(video_path, temp_dir)
                    return await transcribe_audio(audio_path, temp_dir)
                except Exception as e:
                    logger.warning(f"Audio extraction/transcription failed: {e}")
                    return None

            async def run_reverse_image():
                if not frames:
                    return None
                try:
                    return await reverse_image_search(frames)
                except Exception as e:
                    logger.warning(f"Reverse image search failed: {e}")
                    return None

            job.progress = 30
            job.progress_message = "Reading screen, checking for deepfakes & recycled footage..."
            await job.save()

            visual_df_task = asyncio.create_task(run_visual_and_deepfake())
            transcription_task = asyncio.create_task(run_transcription())
            reverse_image_task = asyncio.create_task(run_reverse_image())
            # Let file readers finish before the temporary directory is cleaned up.
            visual, transcript, reverse_image_data = await asyncio.gather(
                visual_df_task, transcription_task, reverse_image_task, return_exceptions=True
            )
            for value in (visual, transcript, reverse_image_data):
                if isinstance(value, BaseException):
                    raise value
            visual_description, deepfake_result = visual

            job.progress = 55
            job.progress_message = "Audio + visual analysis complete..."
            await job.save()
        else:
            logger.info("Video download failed — subtitle-only mode")
            job.progress = 20
            job.progress_message = "Video download failed, using subtitles..."
            await job.save()

        has_transcript = bool(transcript and len(transcript.strip()) >= 10)
        has_visual = bool(visual_description and len(visual_description.strip()) >= 40)

        # If we have neither spoken content nor visual content, we can't fact-check anything.
        if not has_transcript and not has_visual:
            job.status = "failed"
            job.error = (
                "Could not extract speech, captions, or readable visual content from this video. "
                "The platform may be blocking downloads from our server, or the video has no "
                "analyzable content."
            )
            await job.save()
            return

        # If transcript is missing but we have visual content, proceed with a placeholder so the
        # fact-checker still runs against on-screen text and visible claims. Be explicit about
        # what happened so users don't assume the video was silent when it wasn't.
        if not has_transcript:
            transcript = (
                "(Speech recognition couldn't parse the audio on this video. This usually "
                "happens when background music drowns out the speech, the audio is heavily "
                "compressed, or the speaker isn't in English. Fact-checking proceeded using "
                "on-screen text and visual content instead.)"
            )

        if not deepfake_result:
            deepfake_result = DeepfakeResult(
                is_deepfake=False, confidence=0, risk_level="unknown",
                analysis=(
                    "Deepfake analysis was skipped because the video file could not be "
                    "downloaded. Only the transcript/captions were analyzed."
                ),
                indicators=[],
            )

        # A completed empty search is still a completed attempt. Never pay to repeat it.
        web_context_override = None
        if early_web_task is not None:
            try:
                web_context_override = await early_web_task
            except OutOfCredits:
                raise
            except Exception:
                logger.warning("Early web search unavailable")
                web_context_override = ("", [])

        job.progress = 65
        job.progress_message = "Searching web for context..." if not web_context_override else "AI analyzing claims..."
        await job.save()

        job.progress = 75
        job.progress_message = "AI analyzing claims..."
        await job.save()

        result = await fact_check_transcript(
            transcript, job.video_url, visual_description, reverse_image_data,
            web_context_override=web_context_override,
        )

        job.progress = 95
        job.progress_message = "Compiling results..."
        await job.save()

        check_id = str(uuid.uuid4())
        claims = [
            ClaimResult(
                claim=c.get("claim", ""),
                verdict=c.get("verdict", "Unknown"),
                explanation=c.get("explanation", ""),
                sources=c.get("sources", []),
            )
            for c in result.get("claims", [])
        ]

        reverse_image_obj = None
        if reverse_image_data:
            reverse_image_obj = ReverseImageResult(
                enabled=reverse_image_data.get("enabled", False),
                frame_url=reverse_image_data.get("frame_url"),
                matches=reverse_image_data.get("matches", []) or [],
                earliest_date=reverse_image_data.get("earliest_date"),
                note=reverse_image_data.get("note", ""),
            )

        response_data = FactCheckResponse(
            id=check_id,
            overall_verdict=result.get("overall_verdict", "Unable to Determine"),
            confidence_score=result.get("confidence_score", 0),
            summary=result.get("summary", ""),
            transcript=transcript,
            visual_description=visual_description,
            claims=claims,
            sources=result.get("sources", []),
            deepfake=deepfake_result,
            reverse_image=reverse_image_obj,
            video_url=job.video_url,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        await log_scan(job.user_id, job.video_url, check_id)

        job.progress = 100
        job.progress_message = "Analysis complete!"
        job.status = "completed"
        job.result = response_data.model_dump()
        await job.save()

    except HTTPException as he:
        job.status = "failed"
        job.error = str(he.detail)
        await job.save()
    except Exception as e:
        logger.error(f"Background fact-check error: {e}", exc_info=True)
        job.status = "failed"
        # The exception text can hold internal details (paths, upstream API
        # errors); it is in the log above, the user gets a plain message.
        job.error = "Analysis failed. Please try again or use another link."
        await job.save()
    finally:
        if early_web_task is not None:
            if not early_web_task.done():
                early_web_task.cancel()
            await asyncio.gather(early_web_task, return_exceptions=True)
        shutil.rmtree(temp_dir, ignore_errors=True)
