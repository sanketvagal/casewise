# 13: Live triage box + deploy

**What to build:** A "try your own ticket" box in the demo that triages a reviewer's own ticket live and shows its trace. Usage is rate-limited and capped per day so a public link can't run up costs. The demo is deployed to a public URL.

**Blocked by:** 12

**Status:** ready-for-agent

- [ ] The live box runs the real pipeline and shows the decision, handoff packet (if escalated) and trace
- [ ] Per-session rate limit and a global daily cap; once the cap is reached, the box explains that and the precomputed views keep working
- [ ] The API key is read from deployment secrets and never committed
- [ ] Deployed to a free public host, with the URL recorded for the README
- [ ] ADR written for the cost-protection design

## Comments

### 2026-12-05: design decisions (grilling session)

- **Host:** Streamlit Community Cloud, entrypoint `demo/app.py`, branch `main`. Dependencies through `demo/requirements.txt` (package with the `live` and `demo` extras, CPU-only torch); `uv.lock` stays the source of truth locally.
- **Embeddings:** the same sentence-transformers MiniLM as the evals, so the live box makes the decisions the evaluation measured. Loaded once per process. If it doesn't fit the host, stop and ask; don't switch to ONNX silently.
- **Threat:** exhausting the free-tier Groq quota (200k tokens/day), not money. The demo runs on a separate Groq account so reviewers can never block eval work.
- **Limits:** 3 tickets per session per 10 minutes; 50 tickets per UTC day globally (≤ ~150k tokens). Counted in tickets; every submission counts, examples included. In-memory counter, reset at UTC midnight and on restart; a Groq daily-quota 429 also marks the day as capped.
- **Limiter:** a Streamlit-free `RateLimiter` in `src/casewise/` with an injectable clock, unit-tested. The demo only wires it up.
- **Fail fast:** the live path uses a Groq client with ~1 retry and a ~30 s timeout. Eval settings and the cache key are unchanged.
- **Form:** subject (≤150 chars), body (≤2,000), selects for role / practice size / plan tier, timestamp now. Three example tickets (auto-reply, safety rule, no answer) whose calls are cache hits.
- **Data:** notice "Synthetic demo — don't paste real patient or personal data". Traces and any cache stay on the host's disposable disk; nothing is committed.
- **UI:** a fourth page "Try your own ticket" after the precomputed pages, which stay the default. The replay page's graph/steps/outcome rendering moves into a shared renderer. At the cap the form stays visible with submit disabled, an explanation of the reset, and links to the other pages.
- **ADR 14:** "Protecting the live demo's quota".
- **Deploy:** the author creates the Groq account, the Streamlit app and the secret; Claude verifies the deployed app and records the URL in the README ("Live demo") and here.

### 2026-12-05: built, awaiting deploy

On branch `13-live-triage`. `demo/views/live.py` ("Try your own ticket"), `demo/trace_view.py` (renderer shared with replay), `casewise.ratelimit.RateLimiter` (9 unit tests), `LiveGateway(retries=, timeout_s=)`, `ProviderRateLimited` (Groq 429, `daily` from "per day" in the message), `CachedGateway(record=False)`, `demo/requirements.txt`, ADR 14. Examples gen-248 / gen-286 / gen-394 run from the committed cache with no key (smoke-tested). One change from the decisions above: reviewer tickets are not written to any cache at all (`record=False`), rather than to the host's ephemeral cache.

Checked locally: a custom ticket triaged live in 4.2 s with the cache untouched; embedding model peak RSS ~750 MB; `demo/requirements.txt` resolves for Linux x86_64 / Python 3.12 with CPU torch and no CUDA packages. Not checked: a real Linux install, and the page in a browser (Chrome extension not connected). Both get checked on the deployed app.
