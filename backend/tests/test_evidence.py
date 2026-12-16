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
    assert report["overall_verdict"] == report["claims"][0]["verdict"] == UNKNOWN
    assert report["confidence_score"] == 0 and not report["sources"]


def test_some_claims_unsupported():
    report = prepare_report({"overall_verdict": "True", "claims": [
        {"claim": "A", "verdict": "True", "sources": ["S1"]},
        {"claim": "B", "verdict": "False", "sources": []}]}, POOL)
    assert report["overall_verdict"] == UNKNOWN
    assert report["claims"][0]["verdict"] == "True"
    assert report["claims"][1]["verdict"] == UNKNOWN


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
    assert job.result["overall_verdict"] == ("True" if pool else UNKNOWN)
    search.assert_awaited_once()
    generate.assert_awaited_once()
    assert generate.await_args.kwargs["max_tokens"] <= 4096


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
