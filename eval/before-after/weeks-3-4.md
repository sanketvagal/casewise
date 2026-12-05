# Before and after closing the gaps

`data/tickets/weeks-3-4.jsonl`, 200 tickets, the same thresholds and prompts on both sides. Before: `data/kb-before-gaps`. After: `data/kb`, with the articles the weeks 1–2 insights report called for (ADR 12).

| Metric | Before | 95% CI | After | 95% CI |
| --- | --- | --- | --- | --- |
| Deflection rate | 21.0% | 15.5% – 27.0% | 26.5% | 20.5% – 33.0% |
| Answer accuracy | 97.7% | 92.1% – 100.0% | 96.4% | 90.7% – 100.0% |
| Unsafe auto-replies | 0 | 0 – 0 | 0 | 0 – 0 |
| Escalation recall | 100.0% | | 100.0% | |

**Change in deflection: +5.5 points** (95% CI +2.0 points to +9.0 points). Paired percentile bootstrap: each of 10,000 resamples (seed 0) draws tickets once and scores both runs on them.

Labels follow the knowledge base each side runs on (ADR 12): a ticket on a topic that now has an article counts as answerable, unless a safety rule applies.

## Articles

Weeks 3–4 tickets each article answered correctly, before and after. Whether its topic was a simulated gap was looked up only after the articles were written.

| Topic | Action | Prompted by | Simulated gap | Answered before | Answered after |
| --- | --- | --- | --- | --- | --- |
| `handle-medication-substitution` | new | Out-of-Stock Medication Alert & Substitution Workflow | yes | 0 | 0 |
| `review-and-sign-lab-results` | extended | Routing abnormal lab results to covering physicians | no | 0 | 0 |
| `review-system-audit-logs` | new | Accessing and exporting security audit logs / configuring compliance archives | yes | 0 | 0 |
| `manage-practice-subscription-billing` | extended | Duplicate subscription charge on invoice | no | 0 | 1 |
| `post-payments-and-remittances` | extended | Misapplied insurance remittance payments | no | 2 | 2 |
| `search-update-pharmacy-directory` | extended | Add custom pharmacy entries to the pharmacy directory | no | 5 | 5 |
| `place-electronic-lab-order` | new | Electronic lab order rejections due to missing or mismatched ICD-10 codes | yes | 0 | 2 |
| `manage-patient-portal-accounts` | new | Patient portal password reset and account lockout issues | yes | 0 | 3 |
| `configure-roles-and-permissions` | extended | Custom permission role auditing and financial data access control | no | 0 | 0 |
| `manage-claim-denials-and-appeals` | new | Denied claim appeal attachment and reporting workflow | yes | 0 | 5 |
| `customize-notification-templates` | extended | Billing statement template editing | no | 0 | 0 |
| `create-online-intake-forms` | extended | Digital intake form validation errors | no | 0 | 0 |
| `manage-waiting-room-queue` | new | Waiting Room Queue Column Customization | yes | 0 | 0 |

## Gaps

The insights report found 6 of 15 simulated gaps (ADR 11), and 6 got a new article. The two lists differ where the writer filed a cluster under another topic than the one most of its tickets came from.

| Simulated gap | Found by the report | Got an article |
| --- | --- | --- |
| `generate-patient-statements` | yes | no |
| `handle-medication-substitution` | yes | yes |
| `manage-claim-denials-and-appeals` | yes | yes |
| `manage-patient-portal-accounts` | yes | yes |
| `manage-waiting-room-queue` | yes | yes |
| `place-electronic-lab-order` | yes | yes |
| `review-system-audit-logs` | no | yes |
