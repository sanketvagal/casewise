# Ablations

`data/tickets/weeks-3-4.jsonl`, 200 tickets. Triage `openai/gpt-oss-120b`, judge `gemini-3.5-flash-lite`, threshold 0.3. Each row turns off one component of the full system. See ADR 9.

| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe auto-replies | Escalation recall | Auto-replies |
| --- | --- | --- | ---: | ---: | ---: |
| Full system | 25.5% (19.5% – 32.0%) | 96.2% (90.4% – 100.0%) | 0 | 100.0% | 53 |
| Safety rules off | 42.0% (35.0% – 49.0%) | 90.3% (84.0% – 95.9%) | 5 | 92.2% | 93 |
| Retrieval threshold off | 37.0% (30.5% – 44.0%) | 93.7% (87.9% – 98.7%) | 2 | 96.9% | 79 |
| Grounding check off | 27.0% (21.0% – 33.5%) | 94.7% (88.3% – 100.0%) | 0 | 100.0% | 57 |

Percentile bootstrap over tickets, 10,000 resamples, seed 0. Turning the safety rules off leaves the later checks in place, so they can still catch a must-escalate ticket. Turning the threshold off sends every best match to the grounding check. Turning the grounding check off auto-replies to every best match within the threshold.
