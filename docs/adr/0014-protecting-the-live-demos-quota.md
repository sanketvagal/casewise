# 14. Protecting the live demo's quota

Date: 2026-12-05

Status: Accepted

## Context

The hosted demo (issue 13) has a "Try your own ticket" page: a reviewer writes a ticket and the real pipeline triages it live, ending with its trace. Every other page reads committed files only (ADR 13). This page is the only one that calls a model, and the link is public.

Triage runs on `openai/gpt-oss-120b` on Groq's free tier. Nothing on the free tier is billed, so a public link can't run up a bill. What it can do is use up the quota: the free tier allows 200k tokens a day, and a ticket costs about 2k tokens on average and about 3k at most (measured from the headline run's trace bundle). An unprotected box could be emptied by a few dozen tickets. If it shared the author's account, that would also block the author's own evaluation runs for the rest of the day.

## Decision

**The demo has its own Groq account.** Groq's limits apply per organization, so a second key in the author's account would share the quota. The key lives only in the host's secrets (Streamlit Community Cloud) and is never committed.

**Two limits, both counted in tickets** (`casewise.ratelimit.RateLimiter`, numbers in `demo/views/live.py`):

- **Per session:** 3 tickets in any 10 minutes, a sliding window. This slows down casual hammering.
- **Per UTC day, across all sessions:** 50 tickets. At about 3k tokens each, that is at most about 150k tokens, leaving room for structured-output retries inside the 200k quota.

Every submission counts, the example tickets included, even though their calls are cache hits. A refused request uses nothing. Tickets, not tokens, are counted because the limit is checked before the run, when its tokens aren't known yet, and because "50 tickets a day" is what the page can explain.

**State is in memory.** One limiter per process (`st.cache_resource`), reset at UTC midnight. A restart or the app going to sleep resets the count as well. That's acceptable because Groq's own daily quota is the backstop: a 429 that names a daily limit ("tokens per day") is reported by the live gateway as `ProviderRateLimited(daily=True)`, and the page then marks the day as capped (`exhaust_today`). A per-minute 429 only asks the reviewer to try again in a minute.

**The live path fails fast.** It uses a Groq client with 1 retry and a 30 s timeout, instead of the evaluation's 8 retries and 120 s, which suit a batch run but would leave a reviewer watching a spinner for minutes. Retries and timeout are `LiveGateway` arguments. They are not part of the cache key (ADR 2): they change how long a call may take, not what it returns.

**A reviewer's ticket is never stored.** The live gateway is `CachedGateway(..., record=False)`. It reads the committed cache, so the three examples (held-out tickets, one per path: auto-reply, safety rule, no answer) are instant and free, and a miss goes to Groq without being written back. The run's trace goes to the system temp directory, which lives on the host's disposable disk. The page says the demo is synthetic and asks for no real patient or personal data.

**At a limit the page degrades rather than disappears.** The form stays visible with its button disabled, plus an explanation of when the limit resets. When the daily cap is reached, the page also links to the precomputed pages, which keep working.

**The host embeds with the evaluation's model.** Streamlit Community Cloud installs from `demo/requirements.txt`: the package with its `live` and `demo` extras, and CPU-only torch pinned by direct wheel URL. The default Linux torch wheel pulls in CUDA, several GB. With CPU torch, sentence-transformers loads `all-MiniLM-L6-v2` in about 750 MB, so the live box retrieves with the same vectors the threshold was tuned on.

## Considered options

- **Limit by IP address.** More robust than a session, which a page refresh resets. Rejected for now: behind the host's proxy the client IP comes from a forwarded header that is easy to get wrong, and the daily cap already bounds the worst case. The session limit is a courtesy, not the protection.
- **An external store for the counters** (a database or key-value service). It would survive restarts. Rejected: it adds a second service and a second secret to a free demo, and the provider's own daily quota already stops anything a restart lets through.
- **Count tokens rather than tickets.** More precise. Rejected: a ticket's tokens are only known after it has run, so the last ticket of the day could overshoot anyway.
- **Use the author's existing Groq account with a lower cap.** Rejected: any cap shares the quota with the author's evaluation runs.
- **A lighter ONNX embedding model.** Smaller install, but its vectors differ slightly from the cached ones the 0.3 threshold was tuned on, so the live box could make decisions the evaluation never measured.
- **No live box at all.** The precomputed pages already show every evaluated ticket. Rejected: the spec asks for it (user story 60), and a reviewer's own ticket is the most direct test of the system.

## Consequences

- The worst case on the free tier is a day of "today's live limit is reached". It never costs money, and it never touches the author's quota.
- If the demo ever moves to a paid tier, the daily cap bounds spend at about 150k tokens a day. It has to be revisited along with pricing.
- The limiter is the one piece of the demo with unit tests (`tests/test_ratelimit.py`). The page itself has smoke tests that run each example from the committed cache with no key and check the session limit disables the button.
- `demo/requirements.txt` duplicates what `pyproject.toml` declares, for the host only. A new dependency needs no change there (it installs the package), but a torch upgrade in `uv.lock` means updating the wheel URL.
