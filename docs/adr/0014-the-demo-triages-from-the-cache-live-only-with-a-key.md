# 14. The demo triages from the cache; live only with a key

Date: 2026-12-05

Status: Accepted

## Context

The spec asked for a "try your own ticket" box on the hosted demo (user story 60): a reviewer writes a ticket and the real pipeline triages it live, within a rate limit and a daily cap (user story 12). Every other page reads committed files only (ADR 13).

Triage runs on `openai/gpt-oss-120b` on Groq's free tier. Nothing on the free tier is billed, so a public link can't run up a bill. What it can do is use up the quota: 200k tokens a day, as far as we know shared by every key in a Groq organization. A ticket costs about 2k tokens on average and about 3k at most (measured from the headline run's trace bundle). So a public box needs one of these:

- its own Groq account
- the author's account with a low cap, which still eats into the quota the author's evaluation runs need
- no key at all

A live box also means the host has to install the embedding model, CPU torch included, and hold it in about 750 MB of memory.

## Decision

**The hosted demo has no model API key.** Its "Triage a ticket" page offers eight held-out tickets from the headline run, one per path through triage:

- auto-reply: gen-248
- the auto-reply the evaluation marked wrong: gen-361
- four safety rules: gen-286, gen-316, gen-257, gen-350
- no answer in the knowledge base: gen-394
- grounding check: gen-251

Picking one runs the pipeline for real, now: safety rules, retrieval over a freshly built vector store, the threshold and grounding checks, and the graph. Every model reply comes from the committed cache through a replay-only `CachedGateway`, so a call the cache doesn't hold fails instead of reaching a model. The result is shown like a replayed trace, together with what the evaluation concluded about that ticket.

**With a key, the same page triages your own ticket.** This is for running the demo locally (`--extra live`, `GROQ_API_KEY` in `.env`), or for a later deployment that gets a key. It shows a free-text form, and the eight tickets become buttons that fill it in. Model calls the cache doesn't hold go to Groq. This mode is protected as follows:

- **Two limits, both counted in tickets** (`casewise.ratelimit.RateLimiter`, numbers in `demo/views/live.py`): 3 tickets per session in any 10 minutes, and 50 per UTC day across all sessions (at most about 150k tokens). A refused request uses nothing. Tickets are counted, not tokens, because the check happens before the run, when its tokens aren't known yet.
- **The state lives in memory**, one limiter per process, reset at UTC midnight and on restart. Groq's own quota is the backstop. When a 429 names a daily limit, the live gateway raises `ProviderRateLimited(daily=True)` and the page marks the day as capped. A per-minute 429 only asks the reviewer to try again in a minute.
- **It fails fast:** 1 retry and a 30 s timeout, instead of the evaluation's 8 retries and 120 s. Both are `LiveGateway` arguments and are not part of the cache key (ADR 2).
- **A reviewer's ticket is never stored.** The gateway is `CachedGateway(..., record=False)`, and the trace goes to the system temp directory.
- **At a limit the page degrades rather than disappears.** The button is disabled, the page says when the limit resets, and the daily cap links to the precomputed pages.

**The host installs only the package with its `demo` extra** (`demo/requirements.txt`). Cache hits never load a provider SDK or the embedding model, so neither the Groq SDK nor torch is installed.

## Considered options

- **A live box on a separate Groq account** (the first design). It gives reviewers the most convincing test of the system, and their use never touches the author's quota. Rejected by the author: it's one more account to own, for a demo.
- **A live box on the author's account with a low cap** (e.g. 20 a day). Rejected: any public traffic eats into the quota that evaluation runs need.
- **Limit by IP rather than session** (live mode). Rejected: behind a host's proxy the client IP comes from a forwarded header that is easy to get wrong, and the daily cap already bounds the worst case.
- **An external store for the counters** (live mode). Rejected: a second service and secret, while the provider's daily quota already stops anything a restart lets through.
- **Only the trace replay page.** It already shows every evaluated ticket. Kept the triage page anyway: it runs the pipeline now rather than reading a stored trace, so it shows the code in this commit working, and it is the same page that triages your own ticket when a key is given.

## Consequences

- The hosted demo can't be broken or used up by traffic, and it needs no secret. Its pipeline runs are bit-for-bit reproducible.
- A reviewer can't test it on a ticket of their own without cloning the repo and supplying a key. User stories 12 and 60 are amended to say so.
- If a prompt or model change leaves the cache without one of the eight examples, the hosted page fails for that example. The smoke tests run all eight with no key, so CI catches it.
- The rate limiter and the fail-fast options exist for live mode, which the hosted demo doesn't use. The limiter has unit tests, and a smoke test runs the page with a placeholder key to check that the session limit disables the button.
