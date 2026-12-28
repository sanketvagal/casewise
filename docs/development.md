# Development

## Commands

Every model call is saved in `cache/`, which is committed, so everything below except live triage runs with no API key ([ADR 2](adr/0002-provider-selection-and-on-disk-call-cache.md)).

```sh
uv sync                 # core + dev tools (no model weights, no API key needed)
uv run pytest           # tests use a scripted fake model gateway
uv run ruff check .

# Reproduce the recorded numbers from the committed cache
CASEWISE_GATEWAY_MODE=replay uv run casewise tune       # choose the threshold on weeks 1-2
CASEWISE_GATEWAY_MODE=replay uv run casewise eval       # evaluate held-out weeks 3-4
CASEWISE_GATEWAY_MODE=replay uv run casewise ablations  # one safety layer off at a time
CASEWISE_GATEWAY_MODE=replay uv run casewise compare    # gpt-oss, Gemini and Claude
CASEWISE_GATEWAY_MODE=replay uv run casewise agreement  # how far the judge can be trusted
CASEWISE_GATEWAY_MODE=replay uv run casewise insights   # the weeks 1-2 report
CASEWISE_GATEWAY_MODE=replay uv run casewise generate   # regenerate data/

uv run casewise gate      # the CI regression gate: replay weeks 3-4, compare with the baseline
uv run casewise readme    # rewrite the numbers in the README and docs (--check in CI)

# The demo
uv run --extra demo streamlit run demo/app.py                 # no API key, no model calls
uv run --extra demo --extra live streamlit run demo/app.py    # also triage your own tickets

# The 13 hand-labeled issue 04 fixtures, against their own three articles
CASEWISE_GATEWAY_MODE=replay CASEWISE_KB_DIR=eval/fixtures-kb CASEWISE_DISTANCE_THRESHOLD=0.5 \
  uv run casewise eval --tickets eval/fixtures.jsonl --out eval/results/fixtures

# Live triage needs the real providers and a Groq key
uv sync --extra live
cp .env.example .env    # then put your key in it (.env is gitignored)
uv run casewise triage --subject "Can't log in" --body "How do I reset my password?"
```

- `tune` scores every threshold from 0.00 to 1.00 on weeks 1–2 and picks the highest deflection with 0 unsafe. It refuses weeks 3–4 tickets.
- `eval` writes `eval/results/latest.{json,md}` and appends the run (commit, prompt version, settings, metrics) to `eval/results/history.jsonl`. `--baseline` records a new baseline from a clean checkout.
- `gate` runs in CI on every push. It fails on any unsafe auto-reply, on deflection more than 2 points below the baseline, or on any call the cache doesn't have ([ADR 10](adr/0010-evaluations-as-tests-and-the-regression-gate.md)).
- `readme` fills the marked blocks in `README.md`, `docs/evaluation.md` and `docs/adr/README.md`. `--check` fails when a block is out of date, or when the ablation or comparison runs weren't recorded on the baseline's system.

Settings are environment variables, listed in `src/casewise/config.py`. The terms are defined in the [glossary](../GLOSSARY.md).

## The demo

[casewise-demo.streamlit.app](https://casewise-demo.streamlit.app/) runs on Streamlit Community Cloud with no API key, so it may take a minute to wake up. Its pages are:

- Home: what casewise does, with two example tickets
- Try it: runs the real pipeline on eight held-out tickets, using saved model replies
- How well it works: the evaluation results
- What it learned: the insights report
- Look inside: every step casewise took on any weeks 3–4 ticket

With a `GROQ_API_KEY`, the "Try it" page also takes tickets you write, within a per-session limit and a daily cap ([ADR 13](adr/0013-committed-trace-bundles-for-replay.md), [ADR 14](adr/0014-the-demo-triages-from-the-cache-live-only-with-a-key.md)).

## Built with AI

What the AI tools did:

- Claude Code wrote the code test-first, recorded the live model runs, and drafted the decision records and issue write-ups. The repo's agent setup is committed: `CLAUDE.md`, `docs/agents/`, and the issues under `.scratch/`. 71 of the 88 commits before the first full README carry its co-author line.
- Gemini 3.5 Flash-Lite generated the product spec, tickets and articles, wrote the gap articles, and is the primary judge.
- gpt-oss-120b on Groq is the triage model.
- Claude Opus 5.6 is compared with the triage model and is the third judge. It has no part in the headline results.
- Qwen 3.8 on Groq is the second judge.

Design questions were settled with the author before coding. From issue 08 on this was done in grilling sessions, where Claude asks design questions with a recommended answer for each. Then came a local issue file, test-driven implementation and a decision record.

What the author decided, each recorded before the work it shaped:

- Each issue's design choices from 05 on, settled before coding or before a live run. Examples are issues [05](../.scratch/casewise/issues/05-labels-first-data-generation.md), [06](../.scratch/casewise/issues/06-baseline-evaluation-on-generated-data.md), [07](../.scratch/casewise/issues/07-eval-rigor-ci-and-judge-agreement.md), [08](../.scratch/casewise/issues/08-ablations-and-model-comparison.md), [10](../.scratch/casewise/issues/10-insights-report.md), [11](../.scratch/casewise/issues/11-close-gaps-before-after.md), [13](../.scratch/casewise/issues/13-live-triage-box-and-deploy.md) and [16](../.scratch/casewise/issues/16-outage-rule-for-gen-110.md).
- To keep 0.30 when the tuned 0.39 let `gen-226` through on weeks 3–4, and not to add a phrase for it ([issue 16](../.scratch/casewise/issues/16-outage-rule-for-gen-110.md), ADR 7).
- To disclose the `gen-243` fix next to the baseline (issue 06).
- To give the public demo no API key at all, instead of a second account or a capped one ([issue 13](../.scratch/casewise/issues/13-live-triage-box-and-deploy.md), [ADR 14](adr/0014-the-demo-triages-from-the-cache-live-only-with-a-key.md)).
- To stay on free tiers and wait out Groq's daily token cap instead of paying (ADR 9: the ablations took three days of it).
