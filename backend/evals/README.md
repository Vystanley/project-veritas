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

## Matched Claude benchmark, December 2026

Run `python evals/compare_matched.py` from the backend directory. It only reads saved results. It checks the same model stages were used once per case in both runs and prices their recorded tokens. Failure to return a report counts as a miss. The regular replay command skips failures, so use the matched comparison for these files.

| Input | Exact before | Exact after | Any citation before → after | Model calls per run | Estimated credit before → after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Video | 3/8 | 5/8 | 2 → 3 | 26 | $0.2049 → $0.1578 |
| Written claim | 13/15 | 9/15 | 10 → 9 | 30 | $0.1194 → $0.0818 |

We ran the backend locally against live Claude Haiku 4.5 and Sonnet 4.6, with free search only. The baseline was `403e19f`. We reused the same captions and media modes (five frame analyses, three caption-only cases). The candidate also used the public post text captured by the new subtitle step. The previous run had no usable media for three links and no confirmed duration for four. Those seven remained outside the matched video set. There were no retries of billed stages. Wall-clock time, live search results and model output can vary.

The model received neither labels nor curated references. The video score compares the overall rating with a single selected assertion, which may omit other claims in the clip. This small set guided development. It is not a held-out estimate of accuracy on arbitrary videos.

The video changes improved the Moon landing, vaccination, pizza preference and warming examples. Both political ads lost their previous matches. One response failed validation and the other lacked evidence for the central comparison. The recycled clip's caption was recognized, but the model could not establish the footage's origin. Two video reports cited the primary assertion. The third cited only a secondary detail.

On written inputs the model misread a factual assertion as an opinion, downrated an accurate approximation, and missed a population date. It abstained on both mixed political claims and the recycled clip. A real excerpt can be contextual rather than conclusive. For example, a report about unrelated service outages did not establish the nationwide blackout claim. Inspect the sources before relying on a rating.

After this run the parser was hardened for fenced or prefaced JSON and the web report gained inline excerpts. These presentation and parsing changes were tested offline. The failed response was not retried. Prices use [Anthropic's published rates](https://platform.claude.com/docs/en/about-claude/pricing) at test time.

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
