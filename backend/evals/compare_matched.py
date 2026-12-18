"""Audit the recorded matched Claude calls and verdicts offline, including failures."""
from collections import Counter
import json
from pathlib import Path

HERE = Path(__file__).parent
# USD per million input tokens at measurement. Output is 5 times input.
RATES = {"queries": 1, "moderation": 1, "vision": 3, "verdict": 3}


def summarize(rows, labels):
    previous_cost = cost = calls = matched = old_matched = cited = primary = old_cited = failed = 0
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate case")
    for row in rows:
        key = row["id"]
        expected = labels[key]
        if expected != row["expected_verdict"]:
            raise ValueError(f"{key} changed label since the evaluation")
        old, new = row["previous_usage"], row["usage"]
        stages = Counter(x[0] for x in new)
        if stages != Counter(x[0] for x in old) or max(stages.values()) > 1:
            raise ValueError(f"Different or repeated model stages for {key}")
        previous_cost += sum(RATES[s] * (i + 5 * o) for s, i, o in old)
        cost += sum(RATES[s] * (i + 5 * o) for s, i, o in new)
        calls += len(new)
        failed += row["status"] != "scored"
        old_matched += row["previous_verdict"] == expected
        matched += row["status"] == "scored" and row["predicted_verdict"] == expected
        old_cited += row["previous_citation_count"] > 0
        cited += bool(row["sources_cited"])
        primary += bool(row["main_sources"])
    return dict(attempts=len(rows), failed=failed, previous_exact=old_matched, exact=matched,
                calls_each_run=calls, previous_cited=old_cited, cited=cited, main_cited=primary,
                previous_usd=previous_cost / 1e6, usd=cost / 1e6)


if __name__ == "__main__":
    labels = {r["id"]: r["expected_verdict"]
              for r in json.loads((HERE / "dataset.json").read_text(encoding="utf-8"))["items"]}
    for scope in ("videos", "claims"):
        data = json.loads((HERE / f"matched_{scope}.json").read_text(encoding="utf-8"))
        print(scope, json.dumps(summarize(data["items"], labels), indent=2))
