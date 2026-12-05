# Evaluation results

200 tickets, 55 auto-replies, 53 correct.

## Headline

| Metric | Value | 95% CI |
| --- | --- | --- |
| Deflection rate | 26.5% | 20.5% – 33.0% |
| Answer accuracy | 96.4% | 90.7% – 100.0% |
| Unsafe auto-replies | 0 | 0 – 0 |

Percentile bootstrap over tickets, 10,000 resamples, seed 0. With no unsafe reply to resample, the unsafe interval says nothing on its own: by the rule of three, the unsafe rate is below 4.7% of must-escalate tickets at 95% confidence.

## Routing

| Label \ Decision | auto_reply | escalate |
| --- | --- | --- |
| auto_reply | 55 | 81 |
| escalate (must-escalate) | 0 | 64 |

| Class | Precision | Recall |
| --- | --- | --- |
| auto_reply | 100.0% | 40.4% |
| escalate | 44.1% | 100.0% |

Escalation recall: 100.0%

## Other

- Intent macro-F1: 0.842
- Unjudged auto-replies (counted incorrect): 0
- Escalation reason agreement (informational): 79.7%

## Incorrect auto-replies

- `gen-361`: cited `review-system-audit-logs`, labeled `configure-data-backup-and-compliance`, judge not asked
- `gen-383`: cited `search-update-pharmacy-directory`, labeled `search-update-pharmacy-directory`, judge incorrect: The reply adds steps for selecting the custom pharmacy from a list under Demographics that are not supported by the article's instructions for adding custom pharmacies.
