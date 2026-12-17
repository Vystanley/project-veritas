"""Offline regression checks. Never call a provider or the deployed API."""
import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from evals import run_evals
from services.evidence import UNKNOWN, prepare_report
from services import web_search

CASES = json.loads((Path(__file__).parents[2] / "web/src/lib/verdict_cases.json").read_text())
POOL = [{"id": "S1", "url": "https://example.org/a"}, {"id": "S2", "url": "https://example.org/b"}]


@pytest.mark.parametrize("raw,kind", CASES)
def test_shared_verdict_vocabulary(raw, kind):
    expected = {"mixed": "partially true", "unknown": "unverified"}.get(kind, kind.replace("-", " "))
    assert run_evals.normalize_verdict(raw) == expected


def test_source_score_uses_host_and_excludes_non_applicable():
    assert run_evals.source_quality_score([], []) is None
    for url in ["https://example.org/nasa.gov", "https://notnasa.gov",
                "https://nasa.gov.example.org/", "https://user@nasa.gov", "file://nasa.gov"]:
        assert not run_evals.source_quality_score([{"url": url}], ["nasa.gov"])
    assert run_evals.source_quality_score([{"url": "https://science.nasa.gov/a"}], ["NASA.gov"])


def test_partial_credit_and_abstention():
    assert run_evals.verdict_score("Mostly False", "false") == 0.5
    assert run_evals.verdict_score("Misleading", "partially true") == 1
    assert run_evals.verdict_score("unverified", "true") == 0


def test_citation_filtering():
    raw = {"overall_verdict": "Misleading", "confidence_score": 79.6,
           "claims": [{"claim": "Example", "verdict": "Misleading",
                       "sources": [" S2 ", "S2", POOL[1]["url"], "S9", "https://other.example"]}]}
    report = prepare_report(raw, POOL)
    assert report["overall_verdict"] == "Partially True"
    assert report["confidence_score"] == 80
    assert [s["url"] for s in report["sources"]] == [POOL[1]["url"]]
    assert report["claims"][0]["sources"] == [POOL[1]["url"]]


@pytest.mark.parametrize("refs", [[], None, ["S8"], [None, 42], ["https://unlisted.org"]])
def test_no_fallback_to_uncited_search_results(refs):
    report = prepare_report({"claims": [{"claim": "A", "verdict": "False", "sources": refs}],
                             "overall_verdict": "False", "confidence_score": 97}, POOL)
    assert report["overall_verdict"] == report["claims"][0]["verdict"] == "False"
    assert not report["sources"] and not report["claims"][0]["sources"]
    assert "without a verified citation" in report["summary"]


def test_some_claims_unsupported():
    report = prepare_report({"overall_verdict": "True", "claims": [
        {"claim": "A", "verdict": "True", "sources": ["S1"]},
        {"claim": "B", "verdict": "False", "sources": []}]}, POOL)
    assert report["overall_verdict"] == "True"
    assert report["claims"][0]["verdict"] == "True"
    assert report["claims"][1]["verdict"] == "False"
    assert "no matching citation" in report["summary"]


def test_no_paid_requests_by_default(monkeypatch):
    monkeypatch.setattr(run_evals, "run_one", lambda *_: pytest.fail("unexpected scan"))
    monkeypatch.setattr("sys.argv", ["run_evals.py"])
    assert run_evals.main() == 0
    monkeypatch.setattr("sys.argv", ["run_evals.py", "--live"])
    with pytest.raises(SystemExit):
        run_evals.main()


def test_duplicate_queries_never_expand_request_budget(monkeypatch):
    monkeypatch.setattr(web_search, "BRAVE_SEARCH_API_KEY", "mock")
    monkeypatch.setattr(web_search, "TAVILY_API_KEY", "mock")
    for name in ("_ddg_search", "_wikipedia_search", "_brave_search", "_tavily_search"):
        monkeypatch.setattr(web_search, name, AsyncMock(return_value=[]))
    asyncio.run(web_search.multi_provider_search(["A b", "a  B", "c", "C", " ", "d"]))
    assert web_search._tavily_search.await_count == web_search._brave_search.await_count == 2


@pytest.mark.parametrize("with_sources", [False, True])
def test_subtitles_pipeline_calls_search_once(monkeypatch, with_sources):
    """Run the full subtitle-only path with all I/O replaced by local doubles."""
    from types import SimpleNamespace
    for key in ("DB_NAME", "JWT_SECRET", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(key, "test")
    monkeypatch.setenv("MONGO_URL", "mongodb://localhost:27017")
    from services import fact_check as fc
    job = SimpleNamespace(video_url="https://example.org/video", user_id="test", save=AsyncMock())
    monkeypatch.setattr(fc, "download_subtitles", AsyncMock(return_value="Test subtitles here."))
    monkeypatch.setattr(fc, "download_video", AsyncMock(return_value=None))
    monkeypatch.setattr(fc, "log_scan", AsyncMock())
    pool = POOL if with_sources else []
    search = AsyncMock(return_value=("S1" if pool else "", pool))
    monkeypatch.setattr(fc, "search_web_context", search)
    output = {"overall_verdict": "True", "confidence_score": 90, "summary": "Test",
              "claims": [{"claim": "A", "verdict": "True", "sources": ["S1"]}]}
    generate = AsyncMock(return_value=SimpleNamespace(content=[SimpleNamespace(text=json.dumps(output))]))
    monkeypatch.setattr(fc, "_client", SimpleNamespace(messages=SimpleNamespace(create=generate)))
    asyncio.run(fc.process_fact_check_background(job))
    assert job.status == "completed"
    assert job.result["overall_verdict"] == "True"
    search.assert_awaited_once()
    generate.assert_awaited_once()
    assert generate.await_args.kwargs["max_tokens"] <= 2048


def test_report_roundtrip_without_network(monkeypatch, tmp_path):
    from unittest.mock import Mock

    sample = run_evals.ItemResult(
        id="sample", status="scored", expected_verdict="true", predicted_verdict="True",
        verdict_score=1, source_score=1, raw_confidence=0, sources_cited=[POOL[0]["url"]])
    dataset = tmp_path / "cases.json"
    dataset.write_text(json.dumps({"items": [{
        "id": "sample", "video_url": "https://example.org/video", "claim": "Sample",
        "expected_verdict": "true", "expected_source_domains": ["example.org"],
    }]}))
    report = tmp_path / "report.json"
    fake = Mock(return_value=sample)
    monkeypatch.setattr(run_evals, "run_one", fake)
    monkeypatch.setattr(run_evals, "DATASET_PATH", dataset)
    monkeypatch.setattr(run_evals, "REPORT_JSON", report)
    monkeypatch.setattr(run_evals, "REPORT_CSV", tmp_path / "report.csv")
    monkeypatch.setattr("sys.argv", ["eval", "--live", "--only", "sample"])
    assert run_evals.main() == 0
    original = report.read_bytes()
    assert json.loads(original)["summary"]["exact_match_rate"] == 1
    monkeypatch.setattr("sys.argv", ["eval", "--replay", str(report)])
    assert run_evals.main() == 0
    assert report.read_bytes() == original
    fake.assert_called_once()


@pytest.mark.parametrize("rating", ["True", "Mostly True", "Partially True", "Mostly False", "False"])
def test_rating_survives_without_inventing_links(rating):
    result = prepare_report({"overall_verdict": rating,
                             "claims": [{"claim": "A", "verdict": rating}]}, [])
    assert result["overall_verdict"] == rating
    assert not result["sources"]


def test_opinion_and_insufficient_evidence_are_not_forced_onto_the_scale():
    for rating, claims in [("True", []), (UNKNOWN, [{"claim": "A", "verdict": UNKNOWN}])]:
        report = prepare_report({"overall_verdict": rating, "claims": claims, "confidence_score": 99}, [])
        assert report["overall_verdict"] == UNKNOWN
        assert report["summary"] and report["confidence_score"] == 0


def test_complete_dataset_and_evidence():
    from models import FactCheckRequest
    path = run_evals.DATASET_PATH
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    sources = json.loads(path.with_name("references.json").read_text(encoding="utf-8"))
    assert len(items) == len({i["id"] for i in items}) == len({i["video_url"] for i in items}) == 15
    assert all(run_evals.ready(i) for i in items)
    assert {s["url"] for s in sources} == {i["reference_url"] for i in items if i["reference_url"]}
    for item in items:
        FactCheckRequest(video_url=item["video_url"])
        if item["expected_verdict"] != "unverified":
            assert run_evals.source_quality_score([{"url": item["reference_url"]}],
                                                  item["expected_source_domains"])


def test_empty_credit_balance_stops_scan_before_any_followup(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from services import budget, content_moderation, fact_check as fc

    frame = tmp_path / "frame.jpg"
    frame.write_bytes(b"test")
    job = SimpleNamespace(video_url="https://example.org/video", user_id="test", save=AsyncMock())
    error = RuntimeError("Your credit balance is too low to access this API")
    error.status_code = 400
    clock = [1000]
    monkeypatch.setattr(budget, "monotonic", lambda: clock[0])
    monkeypatch.setattr(budget, "_paused_until", 0)
    create = AsyncMock(side_effect=error)
    monkeypatch.setattr(content_moderation, "_client", SimpleNamespace(messages=SimpleNamespace(create=create)))
    monkeypatch.setattr(fc, "download_subtitles", AsyncMock(return_value="Test subtitles here."))
    monkeypatch.setattr(fc, "download_video", AsyncMock(return_value="test"))
    monkeypatch.setattr(fc, "extract_frames", AsyncMock(return_value=[frame]))
    for name in ("search_web_context", "analyze_visual_and_deepfake", "fact_check_transcript", "log_scan"):
        monkeypatch.setattr(fc, name, AsyncMock())
    asyncio.run(fc.process_fact_check_background(job))
    assert job.status == "failed" and "out of analysis credits" in job.error
    for name in ("search_web_context", "analyze_visual_and_deepfake", "fact_check_transcript", "log_scan"):
        getattr(fc, name).assert_not_awaited()
    with pytest.raises(budget.OutOfCredits):
        asyncio.run(fc.extract_search_queries("This should be blocked locally."))
    create.assert_awaited_once()
    clock[0] += 61
    budget.check_credits()


def test_full_video_request_budget(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from services import content_moderation, visual_analysis, fact_check as fc

    frame = tmp_path / "frame.jpg"
    frame.write_bytes(b"test")
    job = SimpleNamespace(video_url="https://example.org/video", user_id="test", save=AsyncMock())
    monkeypatch.setattr(fc, "download_subtitles", AsyncMock(return_value="Spoken claim for the test."))
    monkeypatch.setattr(fc, "download_video", AsyncMock(return_value="test"))
    monkeypatch.setattr(fc, "extract_frames", AsyncMock(return_value=[frame]))
    monkeypatch.setattr(fc, "reverse_image_search", AsyncMock(return_value={}))
    monkeypatch.setattr(fc, "multi_provider_search", AsyncMock(return_value=[
        {"url": "https://example.org/a", "title": "Example", "body": "X" * 10000}]))
    monkeypatch.setattr(fc, "log_scan", AsyncMock())
    outputs = {
        100: {"safe": True},
        256: ["test claim"],
        768: {"visual_description": "Test footage with an on-screen claim.", "deepfake": {}},
        2048: {"overall_verdict": "Mostly True", "claims": [
            {"claim": "A", "verdict": "Mostly True", "sources": ["S1"]}]},
    }

    async def respond(**kwargs):
        raw = json.dumps(outputs[kwargs["max_tokens"]])
        return SimpleNamespace(content=[SimpleNamespace(text=raw)])

    create = AsyncMock(side_effect=respond)
    for module in (content_moderation, visual_analysis, fc):
        assert module._client.max_retries == 0
        monkeypatch.setattr(module, "_client", SimpleNamespace(messages=SimpleNamespace(create=create)))
    asyncio.run(fc.process_fact_check_background(job))
    assert job.status == "completed"
    assert job.result["overall_verdict"] == "Mostly True"
    assert job.result["sources"][0]["url"] == "https://example.org/a"
    assert sorted((call.kwargs["max_tokens"], call.kwargs["model"]) for call in create.await_args_list) == [
        (100, "claude-haiku-4-5"), (256, "claude-haiku-4-5"),
        (768, "claude-sonnet-4-6"), (2048, "claude-sonnet-4-6")]
    prompt = create.await_args.kwargs["messages"][0]["content"]
    assert "Spoken claim" in prompt and "on-screen claim" in prompt and "X" * 381 not in prompt
    fc.multi_provider_search.assert_awaited_once()
    fc.log_scan.assert_awaited_once()
