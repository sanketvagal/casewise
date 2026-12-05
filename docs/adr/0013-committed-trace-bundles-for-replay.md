# 13. Committed trace bundles for the demo's trace replay

Date: 2026-12-05

Status: Accepted

## Context

The demo (issue 12) has a trace replay view: pick an evaluated ticket and step through what each node of the triage graph saw, returned and decided, ending with the outcome and its handoff packet. The demo reads only committed files and makes no model calls, so it can be hosted for free.

Every triage run writes a JSONL trace, one record per step, to `traces/`. That folder is gitignored: it holds every run ever made, including the tuning sweeps, about 11,500 files and 148 MB. And a saved run's outcomes don't say which trace is theirs, because nothing linked a ticket to the random `run_id` of its trace.

## Decision

**Each outcome records its trace's `run_id`.** `TicketOutcome.run_id` is set by `evaluate_ticket`. Runs saved before it was recorded have `None`.

**A run that ships gets a trace bundle beside its results.** The bundle is a folder with one file per ticket, `<ticket-id>.jsonl`, copied from that ticket's trace. Writing it replaces the folder, so a stale file from an earlier run can't survive.

- `casewise eval` writes one for every run that isn't an ablation, to `<out>/traces/`. The headline run's bundle is `eval/results/traces/`.
- `casewise before-after` writes one for its before run, to `<out>/traces/before/`, which is `eval/before-after/traces/before/`. Its after run is the same evaluation as the headline run, so it isn't bundled twice.
- Ablation and model-comparison runs get none. Their tables are what matter, and each bundle costs about 2 MB.

**Bundles are always written, not opt-in.** An opt-in flag would let a bundle go stale against its results. The cost is churn: a deliberate re-run rewrites every file, since the `run_id` and step latencies change even when every decision is the same.

**The regression gate ignores bundles.** The gate writes nothing tracked (ADR 10), and a bundle's contents aren't a result.

## Considered options

- **Re-run triage in replay mode when a ticket is picked.** The cache holds every call, so it would make no model calls. Rejected: it breaks as soon as the code drifts from the cache, and it makes the demo depend on the pipeline, the vector store and the knowledge base rather than on files.
- **Embed each ticket's steps in the saved run's outcomes.** Rejected: it makes every results file several times larger, ablation and comparison runs included, and mixes a record of what happened with the scores.
- **Commit `traces/` as it is.** Rejected: 148 MB of mostly tuning runs, still with no link from a ticket to its file.
- **Bundles under a shared `eval/traces/<run>/` folder.** Rejected in favour of beside the results: a run written to a custom `--out`, as the tests do, would otherwise still write into the repo.

## Consequences

- The repo holds two bundles of 200 tickets each, about 4 MB.
- A bundle matches its results file because both are written by the same command from the same run. Its traces carry the `run_id` the results record.
- Re-running `casewise eval` to refresh a bundle also appends a non-baseline line to the results history, like every run does.
