# 20: Add a Claude model to the evaluation

**What to build:** Run the same evaluation with a stronger Claude model and compare it with the two inexpensive models used so far. Then use Claude as another grader.

**Blocked by:** 19, and an Anthropic API key from the author

**Status:** needs-info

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

- [ ] The comparison table has a Claude row, and the headline numbers are unchanged
- [ ] The agreement report includes Claude
- [ ] The cache is committed, so everything replays with no API key
- [ ] ADRs 8 and 9 are updated, and `casewise readme --check` and the gate pass
