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

## Local model check on 17 December 2026

All 15 entries have a label, video URL and a scoped claim. Descriptions and fact-check articles identify the assertions. Media availability, exact transcripts and demo duration limits remain unverified. One case tests an opinion. The other 14 have independent reference links.

The local run used Qwen3.6-35B-A3B (HauhauCS Aggressive, Q4_K_M) on llama.cpp with reasoning off, a 4,096-token context, temperature zero and seed 42. It used the Veritas verdict prompt and citation parser. We provided just the written assertion, with either a shared set of 14 short reference summaries or no references. No expected labels or case-specific reference selection reached the model. Curated summaries make this an easier task than finding evidence online. The model, input and output limit differ from production. Neither run measured video ingestion, speech, vision, search or Claude.

| Development run | Exact matches |
| --- | --- |
| Initial local prompt with references | 8/15 |
| Revised prompt with references | 10/15 |
| Revised prompt without references | 8/15 |

These cases were used during prompt development. The results are descriptive and cannot predict accuracy on new videos. The revised model with references got 9 of 14 factual labels right and abstained on the opinion. It cited the intended reference for all 14 factual cases, yet missed five labels, including the blackout story and the Apollo 17 camera claim. URL matching alone is a poor proxy for factual support.

To check the saved predictions, run these offline commands from the backend directory.

```sh
python evals/run_evals.py --replay evals/local_results.json
python evals/run_evals.py --replay evals/local_no_references.json
```

To generate new predictions, start a local llama.cpp model on 127.0.0.1 port 18627 with a compatible chat template and run the commands below. The script uses loopback only. Use a local model server with no cloud forwarding. Results can vary with model, date and runtime.

```sh
python evals/local_claims.py --output new_results.json
python evals/local_claims.py --no-references --output new_without_sources.json
```

## Adding cases

Keep IDs stable. Choose a short public video, watch it, transcribe the specific claim, and record a human-reviewed expected verdict with independent evidence in the notes. Fill in expected domains and a working URL. Leave unfinished items as TODO. Check the current coverage with the first command above.

## Optional live measurement

Only `--live --only ID` submits a scan. It consumes quota and may incur provider charges. The default destination is the public demo. A local server can still call external providers. A live run replaces report.json and report.csv, so retain any previous results you need before using it. Respect the existing service limits.
