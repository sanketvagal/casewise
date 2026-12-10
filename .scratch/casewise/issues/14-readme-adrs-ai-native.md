# 14: README, ADR index, AI-native section

**What to build:** A README that gets the project across in ten seconds. It opens with the one-liner and the three headline numbers with confidence intervals, followed by the ML, ablation, model-comparison and before-and-after tables, a triage-graph diagram, a plain statement of how data and gaps were simulated, a "Built AI-native" section, the demo link and an index of the ADRs. CI checks that the README numbers match the latest results.

**Blocked by:** 08, 09, 11, 13

**Status:** ready-for-agent

- [ ] The README opens with "casewise: safety-first LLM triage for clinical SaaS support, with evals that prove it." and the three headline numbers with confidence intervals
- [ ] Includes the ML, ablation, model-comparison and before-and-after tables
- [ ] Includes a triage-graph diagram
- [ ] Includes an honest description of the synthetic data, labels-first generation and simulated gaps
- [ ] "Built AI-native" section: what AI tools did, what the author decided, and where the author overruled the AI
- [ ] Includes the demo link and an index linking every ADR
- [ ] A CI check fails when the README numbers don't match the latest results history
- [ ] CLAUDE.md is committed
- [ ] Doesn't name or frame the project around any single company

## Comments

**2026-12-10, grilling decisions**

Order: finish issue 16 first (remaining ablations, ADR 9, PR), then 14, then triage 17. 14 needs no Groq calls, unblocks the video (15), and its check turns 17's later baseline change into a failing check, not silent drift. The README's headline today still shows the issue 06 baseline (21.0%), not history line 9 (25.5%); nothing caught it.

1. **Results first.** Order: one-liner, three headline numbers with CIs, diagram, the four tables (ML, ablation, model comparison, before-and-after), synthetic data, Built AI-native, demo link, ADR index, then a compact "Commands" section that absorbs today's Quick start / Evaluation / Insights / Generated data. Nothing moves out of the README.
2. **Headline = the gate's baseline** (the history line `casewise gate` compares against; line 9 today: 25.5% / 96.2% / 0 unsafe). Two held-out disclosures sit beside it, linking ADR 7: the `gen-243` grounding fix and the 0.39 threshold overridden back to 0.30 (`HELD_OUT_OVERRIDE`).
3. **Escalation recall and reason agreement** on one generated line directly under the three headline numbers.
4. **Generated blocks, not parsed prose.** Every number-bearing block (headline, all four tables) sits between `<!-- casewise:<name> -->` markers. `casewise readme` rewrites them from the committed result files (`eval/results/history.jsonl`, `eval/ablations/latest.json`, `eval/comparison/`, `eval/before-after/weeks-3-4.json`); `casewise readme --check` fails in CI when any block is stale.
5. **ADR index** is a generated block too: one line per ADR (number, title, link); `--check` fails if an ADR file has no entry.
6. **Diagram:** hand-written Mermaid telling the safety story (rules, retrieval threshold, grounding, auto-reply or escalate with handoff packet). A test fails if a node of the real LangGraph graph (`triage.py`) is missing from it.
7. **Synthetic data section** includes a plain Limitations list: rules written against model-generated text, judge kappa 0.33, no product defects in the data, n = 200 held-out tickets.
8. **Built AI-native:** names the tools (Claude Code with the grill / triage / ADR / TDD skill workflow; Gemini for generation and judging; Groq gpt-oss for triage; Qwen as second judge). Claude drafts it only from evidence (ADRs, issue comments, git history), each claim with its source; the author approves or strikes every line before it is committed. No invented overrule stories.
9. **No-company check:** one manual grep of the README at review time, no CI blocklist.
10. **Branching:** 14 branches from `main` after 16 merges; stack on `16-outage-rule` only if the merge is delayed.
