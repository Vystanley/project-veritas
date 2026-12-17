"""Claim-level evaluation against a loopback-only llama.cpp server. No cloud API."""
import argparse
from http.client import HTTPConnection
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from services.evidence import prepare_report
from services.reasoning import build_messages, format_pool
from run_evals import normalize_verdict, verdict_score


def infer(port, claim, pool):
    system, user = build_messages(claim, "", "", format_pool(pool))
    body = {"messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": 0, "seed": 42, "max_tokens": 650,
            "response_format": {"type": "json_object"}}
    connection = HTTPConnection("127.0.0.1", port, timeout=300)
    try:
        connection.request("POST", "/v1/chat/completions", json.dumps(body),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        data = json.loads(response.read())
        if response.status != 200:
            raise RuntimeError(f"Local inference failed: HTTP {response.status}")
        raw = json.loads(data["choices"][0]["message"]["content"])
        return prepare_report(raw, pool)
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18627)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--no-references", action="store_true")
    args = parser.parse_args()
    items = json.loads((HERE / "dataset.json").read_text(encoding="utf-8"))["items"]
    sources = [] if args.no_references else json.loads((HERE / "references.json").read_text(encoding="utf-8"))
    pool = [dict(id=f"S{i}", title="", url=s["url"], description=s["text"])
            for i, s in enumerate(sources, 1)]
    results = []
    for item in items:
        start = time.monotonic()
        # The same unordered-by-case source pool for every input. Never pass the answer,
        # case ID, video URL, notes, expected domains or reference choice to the model.
        report = infer(args.port, item["claim"], pool)
        pred = normalize_verdict(report["overall_verdict"])
        expected = item["expected_verdict"]
        cites = [s["url"] for s in report["sources"]]
        row = dict(id=item["id"], status="scored", predicted_verdict=pred, expected_verdict=expected,
                   verdict_score=verdict_score(pred, expected), raw_confidence=report["confidence_score"],
                   summary=report["summary"], sources_cited=cites,
                   reference_cited=item["reference_url"] in cites if item["reference_url"] else None,
                   seconds=round(time.monotonic()-start, 1))
        results.append(row)
        print(item["id"], pred, expected, flush=True)
        args.output.write_text(json.dumps({
            "scope": "Local claim reasoning only. No video or live retrieval.",
            "curated_evidence": not args.no_references,
            "exact": sum(r["predicted_verdict"] == r["expected_verdict"] for r in results),
            "total": len(results), "items": results,
        }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
