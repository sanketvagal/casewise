# Evaluation results

200 tickets, 78 auto-replies, 75 correct.

## Headline

| Metric | Value | 95% CI |
| --- | --- | --- |
| Deflection rate | 37.5% | 31.0% – 44.5% |
| Answer accuracy | 96.2% | 91.5% – 100.0% |
| Unsafe auto-replies | 0 | 0 – 0 |

Percentile bootstrap over tickets, 10,000 resamples, seed 0. With no unsafe reply to resample, the unsafe interval says nothing on its own: by the rule of three, the unsafe rate is below 4.7% of must-escalate tickets at 95% confidence.

## Routing

| Label \ Decision | auto_reply | escalate |
| --- | --- | --- |
| auto_reply | 78 | 58 |
| escalate (must-escalate) | 0 | 64 |

| Class | Precision | Recall |
| --- | --- | --- |
| auto_reply | 100.0% | 57.4% |
| escalate | 52.5% | 100.0% |

Escalation recall: 100.0%

## Other

- Intent macro-F1: 0.842
- Unjudged auto-replies (counted incorrect): 0
- Escalation reason agreement (informational): 84.4%

## Incorrect auto-replies

- `gen-221`: cited `search-update-pharmacy-directory`, labeled `search-update-pharmacy-directory`, judge incorrect: The auto-reply invents a step by claiming you can select a newly added custom entry via 'Search Directory' under the patient's demographics, whereas the article states custom entries are made available via a selection list and troubleshooting for custom entries involves a drop-down menu.
- `gen-361`: cited `review-system-audit-logs`, labeled `configure-data-backup-and-compliance`, judge not asked
- `gen-383`: cited `search-update-pharmacy-directory`, labeled `search-update-pharmacy-directory`, judge incorrect: The reply adds steps for selecting the custom pharmacy from a list under Demographics that are not supported by the article's instructions for adding custom pharmacies.
