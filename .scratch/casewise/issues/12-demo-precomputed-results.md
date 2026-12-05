# 12: Demo with precomputed results

**What to build:** A Streamlit app a reviewer can explore instantly at no cost. It includes an evaluation dashboard (headline numbers with confidence intervals, ML table, and the ablation, model-comparison and before-and-after tables where those results exist), the weekly insights report, and a trace replay view that steps through the graph's decisions for any evaluated ticket.

**Blocked by:** 06

**Status:** done

- [x] The app reads only committed results, traces and reports, and makes no model calls
- [x] Evaluation dashboard with headline numbers, confidence intervals, confusion matrix and ML metrics
- [x] The ablation, model comparison and before-and-after sections appear once their results exist
- [x] The insights report is shown
- [x] Trace replay: pick a ticket and see each step's input, output, decision and the final outcome with its handoff packet
- [x] Works locally with a single command
- [x] Each evaluated outcome records its trace's `run_id`
- [x] `casewise eval` commits a trace bundle beside its results (`eval/results/traces/<ticket-id>.jsonl`); `casewise before-after` does the same for its before run (`eval/before-after/traces/before/`)
- [x] Trace replay has a run selector (headline, before gaps), filters by confusion cell and escalation cause, and draws the graph with the ticket's path highlighted
- [x] One Streamlit `AppTest` smoke test per page runs in CI
- [x] ADR 13 written for committed trace bundles

## Comments

**2026-12-05, decisions from the grilling session**

- Trace replay reads a committed trace bundle, one file per ticket. `evaluate` records each outcome's `run_id`. Whenever `casewise eval` writes a non-ablated run, it replaces `<out>/traces/` with that run's traces, so the headline bundle is `eval/results/traces/`. `casewise before-after` writes its before run's bundle to `eval/before-after/traces/before/`. A deliberate re-run rewrites every file (`run_id` and latency change); that churn is accepted. The gate ignores traces. Ablation and comparison runs get no bundle. (The grilling first placed bundles under `eval/traces/<run>/`; they moved beside their results so a run written to a custom `--out`, as the tests do, never writes into the repo.)
- The app is `demo/app.py`, outside the package: it is a client of the library. Streamlit is a `demo` optional extra. One command: `uv run --extra demo streamlit run demo/app.py`.
- Multipage app: Evaluation, Insights, Trace replay, each with its own URL.
- Evaluation: headline numbers come from `eval/results/latest.json` (weeks 3-4, KB after the gaps), each with its 95% CI, with judge agreement (kappa) beside them. The confusion matrix and ML table are built from the JSON. The ablation, comparison, before/after and agreement sections render their committed Markdown tables as-is, and are hidden if their file is missing. The fixtures run and tuning sweeps are left out.
- Insights: `data/insights/weeks-1-2.md` as-is, with the gap score (`data/scoring/insights-score.json`) in a separate, labeled callout.
- Trace replay: run selector (headline, before gaps); filters by confusion cell and escalation cause; opens on a wrong auto-reply if there is one; a graphviz drawing of the triage graph with the ticket's path highlighted; then the ticket, one expander per step (decision, latency, tokens, input, output; prompts collapsed), an outcome card (handoff packet or reply and cited article), and a ground-truth box (labels, judge verdict and reason).
- Testing departs slightly from the spec: one Streamlit `AppTest` smoke test per page, Streamlit in the dev group, so CI catches a results-schema change breaking the app. The library change is built test-first on the scripted fake gateway.
- Bundles are regenerated in replay mode: no API calls.

**2026-12-05, done**

`demo/app.py`, three pages, run with `uv run --extra demo streamlit run demo/app.py`. Both trace bundles were regenerated in replay mode: the saved runs only gained `run_id`, metrics are unchanged, and the gate passes. The headline refresh appended a non-baseline history line (clean tree). `.gitignore`'s `traces/` now reads `/traces/`: it matched the bundle folders too. The dashboard captions the ablation and comparison tables as recorded on the pre-gap knowledge base. Five `AppTest` smoke tests in `tests/test_demo.py`. Not checked in a real browser (the Chrome extension wasn't connected); the smoke tests render every page.
