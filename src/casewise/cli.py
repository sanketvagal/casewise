"""The ``casewise`` command line."""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from dotenv import load_dotenv

from casewise import evaluate as evaluate_module
from casewise import readme
from casewise.ablations import ablations_markdown, run_ablations, write_ablations
from casewise.agreement import (
    DEFAULT_RUNS,
    THIRD_JUDGE_PROVIDER,
    add_third_judge,
    agreement_markdown,
    judge_agreement,
    load_run,
    write_agreement,
)
from casewise.before_after import before_after, before_after_markdown, write_before_after
from casewise.cache import CacheMiss
from casewise.compare import comparison_markdown, run_comparison, write_comparison
from casewise.config import COMPONENTS, Settings
from casewise.evaluate import (
    EvalResults,
    append_history,
    evaluate,
    load_history,
    load_labeled_tickets,
    run_record,
    settings_record,
    summary_markdown,
    write_results,
    write_trace_bundle,
)
from casewise.gaps import (
    GapClosing,
    close_gaps,
    closing_markdown,
    write_closing,
    write_knowledge_base,
)
from casewise.gate import (
    DEFAULT_HISTORY,
    DEFAULT_TICKETS,
    decide,
    error_markdown,
    gate_markdown,
    replay_with_misses,
)
from casewise.generate import DEFAULT_SEED, GenerationError, ProductSpec, generate
from casewise.insights import (
    GapScore,
    InsightsReport,
    gap_score,
    gap_score_markdown,
    insights,
    report_markdown,
    triage_escalations,
    write_gap_score,
    write_report,
)
from casewise.kb import load_articles
from casewise.live import LiveUnavailable, build_gateway
from casewise.triage import Ticket, triage
from casewise.tune import HELD_OUT_OVERRIDE, HeldOutTickets, tune, write_tuning


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="casewise")
    commands = parser.add_subparsers(dest="command", required=True)

    triage_cmd = commands.add_parser(
        "triage", help="Triage one ticket: auto-reply with a cited draft, or escalate."
    )
    triage_cmd.add_argument("--ticket-file", type=Path, help="JSON file holding the ticket")
    triage_cmd.add_argument("--subject")
    triage_cmd.add_argument("--body")
    triage_cmd.add_argument("--requester-role")
    triage_cmd.add_argument("--practice-size")
    triage_cmd.add_argument("--plan-tier")
    triage_cmd.add_argument("--timestamp", help="ISO 8601")

    eval_cmd = commands.add_parser(
        "eval", help="Evaluate triage on labeled tickets and write the results."
    )
    eval_cmd.add_argument(
        "--tickets", "--fixtures", type=Path, default=Path("data/tickets/weeks-3-4.jsonl"),
        help="JSONL file of labeled tickets (default: the held-out weeks 3-4)",
    )  # fmt: skip
    eval_cmd.add_argument(
        "--out", type=Path,
        help="Directory for latest.json, latest.md and the history.jsonl it appends to "
        "(default: eval/results; with --disable, eval/ablations/without-<components>)",
    )  # fmt: skip
    eval_cmd.add_argument(
        "--disable", action="append", choices=COMPONENTS, default=[],
        help="Turn a triage component off for an ablation (repeatable). The run is not "
        "a baseline, so it is not appended to the history.",
    )  # fmt: skip
    eval_cmd.add_argument(
        "--baseline", action="store_true",
        help="Mark this run as the baseline the regression gate compares against "
        "(needs a clean checkout)",
    )  # fmt: skip

    gate_cmd = commands.add_parser(
        "gate", help="Replay the evaluation from the cache and fail on a regression."
    )
    gate_cmd.add_argument("--tickets", type=Path, default=DEFAULT_TICKETS)
    gate_cmd.add_argument(
        "--history", type=Path, default=DEFAULT_HISTORY,
        help="Results history holding the baseline (default: eval/results/history.jsonl)",
    )  # fmt: skip

    test_set = Path("data/tickets/weeks-3-4.jsonl")
    ablations_cmd = commands.add_parser(
        "ablations", help="Evaluate with each triage component turned off in turn."
    )
    ablations_cmd.add_argument("--tickets", type=Path, default=test_set)
    ablations_cmd.add_argument(
        "--out", type=Path, default=Path("eval/ablations"),
        help="Directory for latest.json, latest.md and runs/",
    )  # fmt: skip

    compare_cmd = commands.add_parser(
        "compare", help="Evaluate triage on each provider: accuracy, cost and latency."
    )
    compare_cmd.add_argument("--tickets", type=Path, default=test_set)
    compare_cmd.add_argument(
        "--out", type=Path, default=Path("eval/comparison"),
        help="Directory for latest.json, latest.md and runs/",
    )  # fmt: skip
    compare_cmd.add_argument(
        "--backfill-latency", action="store_true",
        help="Re-send cached triage calls that have no recorded latency, only to time "
        "them; their cached answers are kept (needs record mode and API keys)",
    )  # fmt: skip

    agreement_cmd = commands.add_parser(
        "agreement", help="Re-judge saved auto-replies with two more judges; report kappa."
    )
    agreement_cmd.add_argument(
        "--runs", type=Path, nargs="+", default=list(DEFAULT_RUNS),
        help="Saved runs to draw judged replies from (default: weeks 1-2 tuning and "
        "the weeks 3-4 baseline)",
    )  # fmt: skip
    agreement_cmd.add_argument(
        "--sample", type=int, help="Re-judge this many replies, seeded (default: all)"
    )
    agreement_cmd.add_argument("--seed", type=int, default=0)
    agreement_cmd.add_argument(
        "--out", type=Path, default=Path("eval/agreement"),
        help="Directory for latest.json and latest.md",
    )  # fmt: skip

    tune_cmd = commands.add_parser(
        "tune", help="Choose the retrieval distance threshold on weeks 1-2 tickets only."
    )
    tune_cmd.add_argument(
        "--tickets", type=Path, default=Path("data/tickets/weeks-1-2.jsonl"),
        help="JSONL file of weeks 1-2 labeled tickets; any later ticket is refused",
    )  # fmt: skip
    tune_cmd.add_argument(
        "--out", type=Path, default=Path("eval/tuning"),
        help="Directory for weeks-1-2.json and weeks-1-2.md",
    )  # fmt: skip

    insights_cmd = commands.add_parser(
        "insights", help="Cluster escalated weeks 1-2 tickets into a report for Product."
    )
    insights_cmd.add_argument(
        "--tickets", type=Path, default=Path("data/tickets/weeks-1-2.jsonl"),
        help="JSONL file of weeks 1-2 labeled tickets; any later ticket is refused",
    )  # fmt: skip
    insights_cmd.add_argument(
        "--out", type=Path, default=Path("data/insights"),
        help="Directory for weeks-1-2.md and weeks-1-2.json",
    )  # fmt: skip
    insights_cmd.add_argument(
        "--gaps", type=Path, default=Path("data/scoring/uncovered-topics.json"),
        help="The simulated gaps, read only to score the report",
    )  # fmt: skip
    insights_cmd.add_argument(
        "--score-out", type=Path, default=Path("data/scoring/insights-score.json")
    )

    close_cmd = commands.add_parser(
        "close-gaps", help="Write the articles the weeks 1-2 insights report calls for."
    )
    close_cmd.add_argument("--report", type=Path, default=Path("data/insights/weeks-1-2.json"))
    close_cmd.add_argument("--spec", type=Path, default=Path("data/spec.json"))
    close_cmd.add_argument(
        "--base-kb", type=Path, default=Path("data/kb-before-gaps"),
        help="The knowledge base the report was made against; never changed",
    )  # fmt: skip
    close_cmd.add_argument(
        "--out-kb", type=Path, default=Path("data/kb"),
        help="Directory rewritten with the base articles plus the new and extended ones",
    )  # fmt: skip
    close_cmd.add_argument(
        "--out", type=Path, default=Path("data/gaps"),
        help="Directory for articles.json and articles.md",
    )  # fmt: skip

    before_after_cmd = commands.add_parser(
        "before-after", help="Evaluate weeks 3-4 on the knowledge base before and after."
    )
    before_after_cmd.add_argument("--tickets", type=Path, default=test_set)
    before_after_cmd.add_argument("--before-kb", type=Path, default=Path("data/kb-before-gaps"))
    before_after_cmd.add_argument("--after-kb", type=Path, default=Path("data/kb"))
    before_after_cmd.add_argument("--closing", type=Path, default=Path("data/gaps/articles.json"))
    before_after_cmd.add_argument(
        "--gaps", type=Path, default=Path("data/scoring/uncovered-topics.json"),
        help="The simulated gaps, read only to score the result",
    )  # fmt: skip
    before_after_cmd.add_argument(
        "--score", type=Path, default=Path("data/scoring/insights-score.json"),
        help="The insights report's gap score, for the gaps it found",
    )  # fmt: skip
    before_after_cmd.add_argument(
        "--out", type=Path, default=Path("eval/before-after"),
        help="Directory for weeks-3-4.json, weeks-3-4.md and runs/",
    )  # fmt: skip

    generate_cmd = commands.add_parser(
        "generate", help="Generate the fictional clinic world: topics, labeled tickets, articles."
    )
    generate_cmd.add_argument(
        "--out", type=Path, default=Path("data"), help="Directory to write the world into"
    )
    generate_cmd.add_argument("--seed", type=int, default=DEFAULT_SEED)

    readme_cmd = commands.add_parser(
        "readme", help="Rewrite the generated blocks in the README and docs from the results."
    )
    readme_cmd.add_argument("--root", type=Path, default=Path("."), help="The repo root")
    readme_cmd.add_argument(
        "--check", action="store_true",
        help="Change nothing; fail if a block is stale or a result is off the baseline",
    )  # fmt: skip

    args = parser.parse_args(argv)
    # A .env in the working directory supplies API keys and CASEWISE_* settings.
    # Variables already set in the environment win.
    load_dotenv(Path.cwd() / ".env")
    if args.command == "eval":
        return _eval(parser, args)
    if args.command == "gate":
        return _gate(args)
    if args.command == "generate":
        return _generate(args)
    if args.command == "tune":
        return _tune(args)
    if args.command == "insights":
        return _insights(args)
    if args.command == "close-gaps":
        return _close_gaps(args)
    if args.command == "before-after":
        return _before_after(args)
    if args.command == "agreement":
        return _agreement(args)
    if args.command == "ablations":
        return _ablations(args)
    if args.command == "compare":
        return _compare(args)
    if args.command == "readme":
        return _readme(args)
    return _triage(parser, args)


def _eval(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    if args.disable:
        if args.baseline:
            parser.error("an ablation run (--disable) can't be a baseline")
        settings = replace(settings, disabled=frozenset(args.disable))
    if args.baseline:
        commit, dirty = evaluate_module.git_state()
        if commit is None or dirty:
            print(
                "casewise: a baseline must be recorded from a clean git checkout, so its "
                "commit reproduces it. Commit or stash tracked changes first.",
                file=sys.stderr,
            )
            return 1
    out = args.out or (
        Path("eval/ablations") / f"without-{'-'.join(sorted(settings.disabled))}"
        if settings.disabled
        else Path("eval/results")
    )
    labeled = load_labeled_tickets(args.tickets)
    try:
        results = evaluate(
            labeled,
            gateway=build_gateway(settings),
            judge_gateway=build_gateway(settings, provider=settings.judge_provider),
            settings=settings,
        )
    except (CacheMiss, LiveUnavailable) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    # The record reads the git state before the results are written: eval/results/latest.*
    # are tracked, so rewriting them first would mark every run dirty.
    record = run_record(results, settings=settings, tickets=args.tickets, baseline=args.baseline)
    write_results(results, out)
    # History holds baselines (ADR 6); a run with a component turned off isn't one. Only
    # a run that ships gets a trace bundle for the demo's replay (ADR 13).
    if not settings.disabled:
        append_history(record, out)
        write_trace_bundle(results.outcomes, settings.trace_dir, out / "traces")
    print(summary_markdown(results))
    return 0


def _gate(args: argparse.Namespace) -> int:
    # Always replay: the gate runs in CI with no API keys and must never call a model.
    settings = replace(Settings.from_env(), gateway_mode="replay")
    try:
        gateway = build_gateway(settings)
        results, misses = replay_with_misses(
            load_labeled_tickets(args.tickets),
            gateway=gateway,
            judge_gateway=gateway,
            settings=settings,
        )
        verdict = decide(
            metrics=results.metrics if results else None,
            misses=misses,
            history=load_history(args.history),
            tickets=args.tickets,
            settings=settings_record(settings),
        )
    except Exception as error:  # report any failure, so CI shows why the gate failed
        traceback.print_exc()
        _gate_report(error_markdown(error))
        return 1
    _gate_report(gate_markdown(verdict))
    return 0 if verdict.passed else 1


def _gate_report(report: str) -> None:
    """Print the gate's report, and add it to the CI run's summary when there is one."""
    print(report)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(report + "\n")


def _readme(args: argparse.Namespace) -> int:
    root = args.root.resolve()
    try:
        problems = readme.out_of_step(root)
        if args.check:
            problems += [
                f"{document}: block `{name}` is stale: run `casewise readme`"
                for document, name in readme.stale_blocks(root)
            ]
        else:
            readme.write(root)
    except readme.ReadmeError as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    for problem in problems:
        print(f"casewise: {problem}", file=sys.stderr)
    return 1 if problems else 0


def _ablations(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    try:
        result, runs = run_ablations(
            load_labeled_tickets(args.tickets),
            gateway=build_gateway(settings),
            judge_gateway=build_gateway(settings, provider=settings.judge_provider),
            settings=settings,
            tickets=args.tickets,
        )
    except (CacheMiss, LiveUnavailable) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    write_ablations(result, runs, args.out)
    print(ablations_markdown(result))
    return 0


def _compare(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    try:
        result, runs = run_comparison(
            load_labeled_tickets(args.tickets),
            triage_gateway_for=lambda provider: build_gateway(
                settings, provider=provider, backfill_latency=args.backfill_latency
            ),
            judge_gateway=build_gateway(settings, provider=settings.judge_provider),
            second_judge_gateway=build_gateway(settings, provider=settings.second_judge_provider),
            settings=settings,
            tickets=args.tickets,
        )
    except (CacheMiss, LiveUnavailable, ValueError) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    write_comparison(result, runs, args.out)
    print(comparison_markdown(result))
    return 0


def _agreement(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    try:
        runs = {str(path): load_run(path) for path in args.runs}
        result = judge_agreement(
            runs,
            gateway=build_gateway(settings, provider=settings.second_judge_provider),
            settings=settings,
            sample=args.sample,
            seed=args.seed,
        )
        result = add_third_judge(
            result,
            runs,
            gateway=build_gateway(settings, provider=THIRD_JUDGE_PROVIDER),
            settings=settings,
        )
    except (CacheMiss, LiveUnavailable, ValueError) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    write_agreement(result, args.out)
    print(agreement_markdown(result))
    return 0


def _tune(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    try:
        result = tune(
            load_labeled_tickets(args.tickets),
            gateway=build_gateway(settings),
            judge_gateway=build_gateway(settings, provider=settings.judge_provider),
            settings=settings,
        )
    except HeldOutTickets as problem:
        print(f"casewise: refusing to tune on held out tickets. {problem}", file=sys.stderr)
        return 1
    except (CacheMiss, LiveUnavailable) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    write_tuning(result, args.out)
    print((args.out / "weeks-1-2.md").read_text(encoding="utf-8"))
    if HELD_OUT_OVERRIDE == (result.threshold, settings.distance_threshold):
        print(
            f"The configured threshold stays at {settings.distance_threshold}, not "
            f"{result.threshold}: see HELD_OUT_OVERRIDE in src/casewise/tune.py and ADR 7."
        )
    elif result.threshold != settings.distance_threshold:
        print(
            f"The configured threshold is {settings.distance_threshold}. Set the default "
            f"distance_threshold in src/casewise/config.py to {result.threshold}."
        )
    return 0


def _insights(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    labeled = load_labeled_tickets(args.tickets)
    try:
        gateway = build_gateway(settings)
        escalated = triage_escalations(labeled, gateway=gateway, settings=settings)
        report = insights(escalated, gateway=gateway, settings=settings)
    except HeldOutTickets as problem:
        print(f"casewise: refusing to find insights on held out tickets. {problem}",
              file=sys.stderr)  # fmt: skip
        return 1
    except (CacheMiss, LiveUnavailable) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    write_report(report, args.out)
    # Scoring reads the simulated gaps only after the report is final (ADR 11).
    gaps = json.loads(args.gaps.read_text(encoding="utf-8"))
    score = gap_score(report, labeled, gaps)
    write_gap_score(score, args.score_out)
    print(report_markdown(report))
    print(gap_score_markdown(score))
    return 0


def _close_gaps(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    report = InsightsReport.model_validate_json(args.report.read_text(encoding="utf-8"))
    spec = ProductSpec.model_validate_json(args.spec.read_text(encoding="utf-8"))
    try:
        closing, articles = close_gaps(
            report,
            spec,
            load_articles(args.base_kb),
            gateway=build_gateway(settings, provider=settings.generator_provider),
            settings=settings,
        )
    except (CacheMiss, LiveUnavailable, GenerationError) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    write_knowledge_base(articles, args.out_kb)
    write_closing(closing, args.out)
    print(closing_markdown(closing))
    return 0


def _before_after(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    labeled = load_labeled_tickets(args.tickets)
    runs: dict[str, EvalResults] = {}
    try:
        gateway = build_gateway(settings)
        judge_gateway = build_gateway(settings, provider=settings.judge_provider)
        for side, kb_dir in (("before", args.before_kb), ("after", args.after_kb)):
            runs[side] = evaluate(
                labeled,
                gateway=gateway,
                judge_gateway=judge_gateway,
                settings=replace(settings, kb_dir=kb_dir),
            )
    except (CacheMiss, LiveUnavailable) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    # The simulated gaps are read only now, after every article was written and run.
    score = GapScore.model_validate_json(args.score.read_text(encoding="utf-8"))
    result = before_after(
        runs["before"],
        runs["after"],
        GapClosing.model_validate_json(args.closing.read_text(encoding="utf-8")),
        gaps=json.loads(args.gaps.read_text(encoding="utf-8")),
        gaps_found=score.found,
        tickets=str(args.tickets),
        before_kb=str(args.before_kb),
        after_kb=str(args.after_kb),
    )
    write_before_after(result, runs, args.out)
    # The after run is the headline evaluation, whose bundle `casewise eval` writes.
    write_trace_bundle(runs["before"].outcomes, settings.trace_dir, args.out / "traces" / "before")
    print(before_after_markdown(result))
    return 0


def _generate(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    try:
        tickets = generate(
            gateway=build_gateway(settings, provider=settings.generator_provider),
            settings=settings,
            out_dir=args.out,
            seed=args.seed,
        )
    except (CacheMiss, LiveUnavailable, GenerationError) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    print(f"Wrote {len(tickets)} labeled tickets to {args.out}")
    print((args.out / "generation-report.md").read_text(encoding="utf-8"))
    return 0


def _triage(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if args.ticket_file:
        ticket = Ticket.model_validate_json(args.ticket_file.read_text(encoding="utf-8"))
    elif args.subject and args.body:
        ticket = Ticket(
            subject=args.subject,
            body=args.body,
            requester_role=args.requester_role,
            practice_size=args.practice_size,
            plan_tier=args.plan_tier,
            timestamp=args.timestamp,
        )
    else:
        parser.error("triage needs --ticket-file, or both --subject and --body")

    settings = Settings.from_env()
    try:
        result = triage(ticket, gateway=build_gateway(settings), settings=settings)
    except (CacheMiss, LiveUnavailable) as problem:
        print(f"casewise: {problem}", file=sys.stderr)
        return 1
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
