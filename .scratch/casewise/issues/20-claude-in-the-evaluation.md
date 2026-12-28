# 20: Add a Claude model to the evaluation

**What to build:** Run the same evaluation with a stronger Claude model and compare it with the two inexpensive models used so far. Then use Claude as another grader.

**Blocked by:** 19, and an Anthropic API key from the author

**Status:** ready-for-human

## Needed from the author

- An Anthropic API key in `.env`, never in chat, an issue or a commit. API usage is billed separately from a Claude subscription, so set a spending limit first.
- Which Claude model to use, and a yes to the cost estimate.

## Scope

1. **Model comparison.** Add a Claude row beside `openai/gpt-oss-120b` and `gemini-3.5-flash-lite`: the same 200 weeks 3–4 tickets, prompts, threshold and rules, with nothing tuned for Claude. Report accuracy, deflection, unsafe replies, cost and latency, as in ADR 9.
2. **Another grader.** Have Claude re-grade the replies both judges graded and report its agreement with each. The current pair has a kappa of 0.33 (ADR 8). Claude must not be the only grader of its own replies.

## Settled with the author, 2026-12-27

- The key stays private. The hosted demo gets no key, so ADR 14 stands.
- The results are published in the repo and on the site.
- The headline stays on gpt-oss unless the author decides to switch.
- The two parts are separate runs.

## Before running

- Check current prices and give the author an estimate. Going by gpt-oss's recorded usage (1,595 input and 441 output tokens a ticket), part 1 is about 320,000 input and 90,000 output tokens. Claude's own usage will differ.
- Add an `anthropic` provider to `CHAT_PROVIDERS` in `src/casewise/live.py`, and its price to `compare.PRICES`. Check which request options the chosen model accepts, since the other providers run at temperature 0.
- Weeks 3–4 are held out (ADR 7). If a result leads to a change, disclose it.

## Acceptance

- [x] The comparison table has a Claude row, and the headline numbers are unchanged
- [x] The agreement report includes Claude
- [x] The cache is committed, so everything replays with no API key
- [x] ADRs 8 and 9 are updated, and `casewise readme --check` and the gate pass

## Comments

**2026-12-27.** The author added a key and approved both parts with `claude-opus-5-6`, up to $15 of API credits. Spent: $5.28 at list price ($3.77 for part 1, $1.51 for part 2).

- Part 1 is done. Claude got 71 of 77 auto-replies right, against 75 of 78 for gpt-oss, with 0 unsafe replies, at about 37 times the cost per ticket. gpt-oss stays the triage model (ADR 9).
- Part 2 is recorded but not reported yet. The published agreement report was out of date: it covered 124 replies from the 2026-11-28 runs, while the current runs have 197 judged replies, so `casewise agreement` could not replay. Claude has graded all 197. Qwen has graded 172, and the other 25 wait on Groq's free limit of 100 requests a day. Then `casewise agreement` writes the new report, and the kappa on the site, in `docs/evaluation.md`, the README and ADR 8 needs updating.

**2026-12-27, later.** Part 2 is done. Qwen finished, and `casewise agreement` covers all 197 judged replies with Claude as the third judge. Raw agreement with Gemini is 90.9% for Qwen (kappa 0.315) and 85.3% for Claude (0.158). Both are stricter than Gemini: the headline accuracy of 96.2% would be 91.0% by Qwen and 87.2% by Claude. The headline keeps Gemini (ADR 8). Left for the author: review PR 21, and decide whether to hand-grade the replies the judges split on.
