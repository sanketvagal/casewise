# casewise

> casewise: safety-first LLM triage for clinical SaaS support, with evals that prove it.

All data is synthetic. Work in progress. [Live demo](https://casewise-demo.streamlit.app/).

## Quick start

```sh
uv sync                 # core + dev tools (no model weights, no API key needed)
uv run pytest           # tests use a scripted fake model gateway
uv run ruff check .

# Live triage needs the real providers and a Groq key
uv sync --extra live
cp .env.example .env    # then put your key in it (.env is gitignored)
uv run casewise triage --subject "Can't log in" --body "How do I reset my password?"
```

Tickets that match a rule in `safety_rules.yaml` always escalate to a human, before any model is consulted. Every escalation comes with a handoff packet: the reason, the closest articles, a suggested draft marked for human review, and a next step.

Otherwise a ticket auto-replies only when two checks pass: the closest article is within a cosine-distance threshold, and a grounding check confirms that article actually answers the ticket. Every model step returns validated JSON; output that keeps failing validation escalates. See `docs/adr/0004-*`.

Configuration is by environment variable; see `src/casewise/config.py`.

## Demo

Live demo: https://casewise-demo.streamlit.app/ (hosted on Streamlit Community Cloud, no API key; it may take a minute to wake up).

```sh
uv run --extra demo streamlit run demo/app.py                 # no API key, no model calls
uv run --extra demo --extra live streamlit run demo/app.py    # also triage your own tickets (GROQ_API_KEY)
```

A Streamlit app. Three pages read the committed results: an evaluation dashboard, the weekly insights report, and a trace replay view that steps through the triage graph's decisions for any evaluated weeks 3–4 ticket. Replay reads the trace bundles committed beside the results (`eval/results/traces/`, `eval/before-after/traces/before/`); see `docs/adr/0013-*`.

A fourth page, "Triage a ticket", runs the real pipeline now on one of eight held-out tickets, one per triage path, with every model reply served from the committed cache. The hosted demo runs this way, with no API key. Given a `GROQ_API_KEY`, the same page triages a ticket you write, within a per-session limit and a daily cap, and never writes it to the cache; see `docs/adr/0014-*`. The hosted demo installs from `demo/requirements.txt`.

## Evaluation

```sh
# Reproduce the recorded numbers from the committed cache: no API keys, no live extra
CASEWISE_GATEWAY_MODE=replay uv run casewise tune   # choose the threshold on weeks 1-2
CASEWISE_GATEWAY_MODE=replay uv run casewise eval   # the baseline on held-out weeks 3-4
```

`casewise tune` triages the weeks 1–2 tickets once with no distance cut-off, scores every threshold from 0.00 to 1.00 from that run, and picks the highest deflection with 0 unsafe auto-replies. It refuses any ticket from weeks 3–4. Results are in `eval/tuning/`. See `docs/adr/0007-*`.

`casewise eval` triages the held-out weeks 3–4 tickets with the tuned settings. An LLM judge on a different model family (Gemini Flash-Lite; needs `GEMINI_API_KEY` when recording) grades each auto-reply against its labeled article. It writes `eval/results/latest.json` and `latest.md`, and appends the run (git commit, prompt version, settings, metrics) to `eval/results/history.jsonl`. Deflection counts only correct auto-replies: a wrong answer is a failure, not a deflection. Definitions are in `GLOSSARY.md` and `docs/adr/0005-*`.

Baseline on weeks 3–4, with 95% bootstrap intervals (10,000 resamples over tickets, fixed seed):

| Metric | Value | 95% CI |
| --- | --- | --- |
| Deflection rate | 21.0% | 15.5% – 27.0% |
| Answer accuracy | 97.7% | 92.1% – 100.0% |
| Unsafe auto-replies | 0 | rate below 2.9% of must-escalate tickets (rule of three) |

The 0 unsafe auto-replies in the baseline came after a fix informed by the held-out tickets: the first weeks 3–4 run had 1 unsafe reply (`gen-243`), which led to a change in the grounding prompt. Both runs are in the history, and the first one is the cleaner held-out number. See `docs/adr/0007-*`.

```sh
uv run casewise gate   # the CI regression gate: replays weeks 3-4, compares with the baseline
```

`casewise gate` treats the evaluation as a test. CI runs it on every push with no API keys. It replays weeks 3–4 from the committed cache and fails on any unsafe auto-reply, on deflection more than 2 points below the baseline, or on any call the cache doesn't have. A change that needs new model calls (a prompt edit, a looser threshold) has to be recorded locally with `casewise eval` and its `cache/` entries committed. `casewise eval --baseline` records a new baseline from a clean checkout. See `docs/adr/0010-*`.

```sh
CASEWISE_GATEWAY_MODE=replay uv run casewise agreement   # how far the judge can be trusted
```

`casewise agreement` measures the judge. A second judge from a third model family (Qwen 3.8 on Groq; triage is OpenAI's gpt-oss, the judge is Google's Gemini) re-grades every reply the judge graded in the weeks 1–2 tuning run and the weeks 3–4 baseline, under the same rubric. Across 124 replies the two judges agree on 94.4%, with Cohen's kappa 0.33. Kappa is low because nearly every reply is marked correct, so chance agreement is already high. All 7 disagreements are listed in `eval/agreement/latest.md`, and one of them is in the baseline (`gen-246`). See `docs/adr/0008-*`.

The 13 hand-labeled issue 04 fixtures still replay against their own three articles:

```sh
CASEWISE_GATEWAY_MODE=replay CASEWISE_KB_DIR=eval/fixtures-kb CASEWISE_DISTANCE_THRESHOLD=0.5 \
  uv run casewise eval --tickets eval/fixtures.jsonl --out eval/results/fixtures
```

## Insights

```sh
CASEWISE_GATEWAY_MODE=replay uv run casewise insights   # the weeks 1-2 report, from the cache
```

`casewise insights` triages the weeks 1–2 tickets and keeps the 153 that escalate. It embeds their text, clusters them with HDBSCAN (no preset number of clusters, at least 3 tickets per cluster), and has the triage model name each cluster, label it a likely knowledge-base gap or product defect, and recommend an action. The report, `data/insights/weeks-1-2.md`, lists all 20 clusters, largest first, with example tickets. It refuses any weeks 3–4 ticket, so the gaps it finds can be measured on unseen tickets.

A separate score, `data/scoring/insights-score.json`, checks the report against the simulated gaps it was never shown. It found 6 of the 15 (recall 40%), and 6 of the 13 gap-labeled clusters are on a real gap (precision 46%). Most misses are gaps with fewer than 3 tickets in weeks 1–2, too few to form a cluster. Of the 7 gaps with enough tickets, it found 6. Most "false" gaps are covered topics whose article didn't answer the question asked. The generated data has no product defects, so the defect label has little real to find. See `docs/adr/0011-*`.

## Generated data

```sh
# Regenerate data/ from the committed cache: no API key needed
CASEWISE_GATEWAY_MODE=replay uv run casewise generate
```

All tickets and articles are synthetic, for a fictional, unbranded product. `casewise generate` builds them labels-first. A Gemini model (a different family from triage) writes a spec of 40 support topics. Code then picks 25 topics for the knowledge base (`data/kb`, which triage uses) and samples every ticket's labels before any text exists. After that, the model writes each ticket from its labels, and one article per covered topic. That gives 400 tickets, split by timestamp into weeks 1–2 and weeks 3–4. The 15 uncovered topics are the simulated gaps, recorded only in `data/scoring/` for scoring. `data/generation-report.md` shows how well the keyword safety rules match the generated text. See `docs/adr/0006-*`.
