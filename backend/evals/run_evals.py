#!/usr/bin/env python3
"""Validate the dataset offline. Scans require --live and an explicit item ID."""

import argparse
import csv
import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


HERE = Path(__file__).parent
if __package__ and "." in __package__:
    from ..services.evidence import canonical_verdict, source_host
else:
    sys.path.insert(0, str(HERE.parent))
    from services.evidence import canonical_verdict, source_host

DATASET_PATH = HERE / "dataset.json"
REPORT_JSON = HERE / "report.json"
REPORT_CSV = HERE / "report.csv"

DEFAULT_BASE = "https://veritas-backend-5l6r.onrender.com"
POLL_INTERVAL = 4   # seconds between status checks
MAX_WAIT = 60 * 6   # 6 minutes per item; fail open after that


# --- Verdict normalization ---------------------------------------------------
# The LLM produces free-form verdict strings; we map them to a small canonical
# set so we can compare against ground truth without string-matching headaches.

VERDICT_ORDER = [
    "false", "mostly false", "partially true", "mostly true", "true", "unverified",
]

def normalize_verdict(v: Optional[str]) -> str:
    label = canonical_verdict(v)
    return "unverified" if label == "Unable to Determine" else label.lower()


def verdict_score(predicted: str, expected: str) -> float:
    """1.0 exact match, 0.5 adjacent, 0.0 otherwise. 'unverified' only matches itself."""
    p, e = normalize_verdict(predicted), normalize_verdict(expected)
    if p == e:
        return 1.0
    if p == "unverified" or e == "unverified":
        return 0.0
    try:
        return 0.5 if abs(VERDICT_ORDER.index(p) - VERDICT_ORDER.index(e)) == 1 else 0.0
    except ValueError:
        return 0.0


def source_quality_score(sources: list, expected_domains: list) -> Optional[int]:
    """Domain agreement, not a judgment about whether a page supports a claim."""
    if not expected_domains:
        return None
    domains = {d.strip(". ").lower() for d in expected_domains if d.strip(". ")}
    hosts = [source_host(s.get("url")) for s in sources if isinstance(s, dict)]
    return int(any(host == d or host.endswith("." + d) for host in hosts for d in domains))


def ready(item: dict) -> bool:
    return bool(source_host(item.get("video_url")) and
                item.get("claim", "").strip() not in ("", "TODO") and
                item.get("expected_verdict") in VERDICT_ORDER)


# --- Runner ------------------------------------------------------------------

@dataclass
class ItemResult:
    id: str
    status: str              # "scored" | "skipped_unfilled" | "submit_failed" | "timeout" | "backend_failed"
    expected_verdict: str = ""
    predicted_verdict: str = ""
    verdict_score: float = 0.0
    source_score: Optional[int] = None
    error: str = ""
    raw_confidence: Optional[int] = None
    job_id: str = ""
    elapsed_s: float = 0.0
    sources_cited: list = field(default_factory=list)


def run_one(base_url: str, item: dict) -> ItemResult:
    iid = item["id"]
    if not ready(item):
        return ItemResult(id=iid, status="skipped_unfilled",
                          expected_verdict=item.get("expected_verdict", ""))

    import requests  # offline commands only need the standard library

    started = time.time()
    try:
        # Render's free tier cold-starts in ~50s when the dyno is asleep, so
        # the very first POST of a run can take much longer than a warm one.
        r = requests.post(
            f"{base_url}/api/fact-check/demo",
            json={"video_url": item["video_url"]},
            timeout=120, allow_redirects=False,
        )
    except requests.RequestException as e:
        return ItemResult(id=iid, status="submit_failed", error=f"network: {e}")

    if r.status_code not in (200, 202):
        return ItemResult(
            id=iid, status="submit_failed",
            error=f"HTTP {r.status_code}: {r.text[:300]}",
        )

    try:
        job_id = r.json().get("job_id", "")
    except (ValueError, AttributeError):
        return ItemResult(id=iid, status="submit_failed", error="Invalid submission response")
    if not job_id:
        return ItemResult(id=iid, status="submit_failed", error="no job_id in response")

    # Poll for completion.
    deadline = time.time() + MAX_WAIT
    while time.time() < deadline:
        time.sleep(POLL_INTERVAL)
        try:
            s = requests.get(
                f"{base_url}/api/fact-check/demo/{job_id}/status", timeout=30,
            )
        except requests.RequestException:
            continue
        if 400 <= s.status_code < 500:
            return ItemResult(id=iid, status="backend_failed", job_id=job_id,
                              error=f"HTTP {s.status_code}")
        if s.status_code != 200:
            continue
        try:
            data = s.json()
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        status = data.get("status")
        if status == "completed":
            result = data.get("result")
            if not isinstance(result, dict) or not result.get("overall_verdict"):
                return ItemResult(id=iid, status="backend_failed", error="Missing verdict")
            exp = item.get("expected_verdict", "")
            pred = result.get("overall_verdict", "")
            v_score = verdict_score(pred, exp)
            s_score = source_quality_score(
                result.get("sources", []),
                item.get("expected_source_domains", []),
            )
            return ItemResult(
                id=iid, status="scored",
                expected_verdict=exp, predicted_verdict=pred,
                verdict_score=v_score, source_score=s_score,
                raw_confidence=result.get("confidence_score"),
                job_id=job_id, elapsed_s=round(time.time() - started, 1),
                sources_cited=[s.get("url", "") for s in (result.get("sources") or [])],
            )
        if status == "failed":
            return ItemResult(
                id=iid, status="backend_failed",
                error=data.get("error", "(no error message)"),
                job_id=job_id, elapsed_s=round(time.time() - started, 1),
            )

    return ItemResult(id=iid, status="timeout", job_id=job_id,
                      elapsed_s=round(time.time() - started, 1))


def summarize(results: list[ItemResult]) -> dict:
    scored = [r for r in results if r.status == "scored"]
    applicable = [r.source_score for r in scored if r.source_score is not None]
    return {
        "total_items": len(results),
        "scored": len(scored),
        "skipped_unfilled": sum(1 for r in results if r.status == "skipped_unfilled"),
        "submit_failed": sum(1 for r in results if r.status == "submit_failed"),
        "backend_failed": sum(1 for r in results if r.status == "backend_failed"),
        "timeout": sum(1 for r in results if r.status == "timeout"),
        "exact_match_rate": (
            round(sum(r.verdict_score == 1 for r in scored) / len(scored), 3) if scored else None
        ),
        "avg_verdict_accuracy": (
            round(sum(r.verdict_score for r in scored) / len(scored), 3)
            if scored else None
        ),
        "source_domain_cases": len(applicable),
        "source_quality_rate": round(sum(applicable) / len(applicable), 3) if applicable else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default=os.environ.get("VERITAS_BASE_URL", DEFAULT_BASE))
    ap.add_argument("--only", help="Run only the item with this id")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--replay", type=Path, help="Rescore an existing report JSON offline")
    mode.add_argument("--live", action="store_true", help="Submit one real scan (uses quota)")
    args = ap.parse_args()
    if args.live and not args.only:
        ap.error("--live requires --only ID to prevent accidental batch spending")

    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    items = dataset["items"]
    if args.only:
        items = [i for i in items if i["id"] == args.only]
        if not items:
            print(f"No item with id '{args.only}'", file=sys.stderr)
            return 2

    usable = [i for i in items if ready(i)]
    print(f"Dataset coverage: {len(usable)}/{len(items)} ready")
    if args.replay:
        try:
            rows = json.loads(args.replay.read_text(encoding="utf-8"))["items"]
            if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                raise ValueError("Invalid report items")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            ap.error(f"Cannot read saved report: {exc}")
        labels = {item["id"]: item for item in usable}
        results = []
        for row in rows:
            item = labels.get(row.get("id"))
            pred = row.get("predicted_verdict")
            urls = row.get("sources_cited") or []
            if not item or row.get("status") != "scored" or not isinstance(pred, str) or not pred.strip():
                continue
            if not isinstance(urls, list):
                ap.error("Invalid sources_cited list")
            results.append(ItemResult(
                id=item["id"], status="scored", expected_verdict=item["expected_verdict"],
                predicted_verdict=pred, verdict_score=verdict_score(pred, item["expected_verdict"]),
                source_score=source_quality_score([{"url": url} for url in urls],
                                                  item.get("expected_source_domains", [])),
            ))
        if not results:
            ap.error("No saved predictions for the selected, completed dataset cases")
        print("Offline replay of saved predictions. No new scans or file changes.")
        print(json.dumps(summarize(results), indent=2))
        return 0
    if not args.live:
        for i in items:
            print(i["id"], "ready" if ready(i) else "incomplete")
        print("Offline only. No requests sent or reports overwritten.")
        return 0
    if len(usable) != 1 or len(items) != 1:
        ap.error("Choose one unique, completed case")
    results: list[ItemResult] = []
    for i, item in enumerate(items, 1):
        print(f"[{i}/{len(items)}] {item['id']}...", flush=True)
        res = run_one(args.base_url, item)
        results.append(res)
        print(f"    -> {res.status} "
              f"(verdict={res.verdict_score}, source={res.source_score})")

    summary = summarize(results)
    report = {
        "base_url": args.base_url,
        "summary": summary,
        "items": [r.__dict__ for r in results],
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")

    with open(REPORT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "status", "expected_verdict", "predicted_verdict",
                    "verdict_score", "source_score", "raw_confidence",
                    "elapsed_s", "error"])
        for r in results:
            w.writerow([r.id, r.status, r.expected_verdict, r.predicted_verdict,
                        r.verdict_score, r.source_score, r.raw_confidence if r.raw_confidence is not None else "",
                        r.elapsed_s, r.error])

    print("\n--- Summary ---")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print(f"\nWrote {REPORT_JSON} and {REPORT_CSV}")
    return 0 if summary["scored"] else 1


if __name__ == "__main__":
    sys.exit(main())
