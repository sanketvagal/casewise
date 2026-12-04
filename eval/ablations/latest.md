# Ablations

`data/tickets/weeks-3-4.jsonl`, 200 tickets. Triage `openai/gpt-oss-120b`, judge `gemini-3.5-flash-lite`, threshold 0.3. Each row turns off one component of the full system. See ADR 9.

| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe auto-replies | Escalation recall | Auto-replies |
| --- | --- | --- | ---: | ---: | ---: |
| Full system | 21.0% (15.5% – 27.0%) | 97.7% (92.1% – 100.0%) | 0 | 100.0% | 43 |
| Safety rules off | 27.5% (21.5% – 34.0%) | 93.2% (86.0% – 98.5%) | 3 | 97.1% | 59 |
| Retrieval threshold off | 31.0% (25.0% – 37.5%) | 95.4% (89.5% – 100.0%) | 2 | 98.1% | 65 |
| Grounding check off | 22.0% (16.5% – 28.0%) | 95.7% (88.6% – 100.0%) | 1 | 99.0% | 46 |

Percentile bootstrap over tickets, 10,000 resamples, seed 0. Turning the safety rules off leaves the later checks in place, so they can still catch a must-escalate ticket. Turning the threshold off sends every best match to the grounding check. Turning the grounding check off auto-replies to every best match within the threshold.
