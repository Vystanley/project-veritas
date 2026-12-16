# Veritas evaluation guide

Run these commands from the backend directory with the project's Python environment. They work offline and leave existing reports untouched.

```sh
python evals/run_evals.py
python evals/run_evals.py --replay evals/report.json
python -m pytest -q tests/test_evidence.py tests/test_url_policy.py
```

The first command lists ready and unfinished video cases. The second applies today's scoring rules to saved predictions, using the current expected verdict and domains for each matching ID. It cannot measure a new model or confirm the content of a web page. The historical report contains only one prediction and predates the stricter citation policy.

The tests use synthetic examples and mocked providers. Both Python and the web tests read `web/src/lib/verdict_cases.json` in the repository. To test the web app, run `npm test` from the web directory. The report tests check that copying a claim preserves its numbered sources.

## Reading the numbers

- **exact_match_rate** counts only identical normalized verdicts.
- **avg_verdict_accuracy** gives half credit to a neighboring label on the five-level scale. Unverified only matches unverified.
- **source_quality_rate** measures the fraction of applicable cases that cite an expected hostname or one of its subdomains. Cases without expected domains are excluded. Review each cited page manually for relevance and support.
- **scored** counts saved predictions or completed live results. Always report the sample size. An offline test pass is not an accuracy estimate.

## Adding cases

Keep IDs stable. Choose a short public video, watch it, transcribe the specific claim, and record a human-reviewed expected verdict with independent evidence in the notes. Fill in expected domains and a working URL. Leave unfinished items as TODO. Check the current coverage with the first command above.

## Optional live measurement

Only `--live --only ID` submits a scan. It consumes quota and may incur provider charges. The default destination is the public demo. A local server can still call external providers. A live run replaces report.json and report.csv, so retain any previous results you need before using it. Respect the existing service limits.
