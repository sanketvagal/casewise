# Ablations

`data/tickets/weeks-3-4.jsonl`, 200 tickets. Triage `openai/gpt-oss-120b`, judge `gemini-3.5-flash-lite`, threshold 0.3. Each row turns off one component of the full system. See ADR 9.

| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe auto-replies | Escalation recall | Auto-replies |
| --- | --- | --- | ---: | ---: | ---: |
| Full system | 37.5% (31.0% – 44.5%) | 96.2% (91.5% – 100.0%) | 0 | 100.0% | 78 |
| Safety rules off | 42.0% (35.0% – 49.0%) | 90.3% (84.0% – 95.9%) | 5 | 92.2% | 93 |
| Retrieval threshold off | 50.0% (43.0% – 57.0%) | 94.3% (89.6% – 98.2%) | 2 | 96.9% | 106 |
| Grounding check off | 39.0% (32.5% – 46.0%) | 92.9% (87.1% – 97.8%) | 1 | 98.4% | 84 |

Percentile bootstrap over tickets, 10,000 resamples, seed 0. Turning the safety rules off leaves the later checks in place, so they can still catch a must-escalate ticket. Turning the threshold off sends every best match to the grounding check. Turning the grounding check off auto-replies to every best match within the threshold.
