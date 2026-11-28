# Judge agreement

Primary judge `gemini-3.5-flash-lite`, second judge `qwen/qwen3.8-27b`, same rubric and labeled article. See ADR 8.

Runs: `eval/tuning/weeks-1-2.json`, `eval/results/latest.json`. 124 judged auto-replies, 124 re-judged with a verdict from both (seed 0).

- Raw agreement: 94.4%
- Cohen's kappa: 0.334

| Primary \ Second | correct | incorrect |
| --- | ---: | ---: |
| correct | 115 | 3 |
| incorrect | 4 | 2 |

Kappa corrects agreement for chance. When nearly every reply is correct, chance agreement is already high, so a few disagreements pull kappa down a long way. Read it with the raw agreement and the disagreements below.

## Disagreements (7)

- `gen-049` (eval/tuning/weeks-1-2.json): primary **correct**: The auto-reply accurately addresses the troubleshooting steps outlined in the article for search issues and custom pharmacy entry problems without adding unsupported facts or promises. Second **incorrect**: The auto-reply omits the critical permission requirement that only staff with Medical Assistant or Provider roles can modify pharmacy favorites, which is a necessary condition for the user to successfully add a custom entry as requested in the ticket.
- `gen-053` (eval/tuning/weeks-1-2.json): primary **incorrect**: The auto-reply contradicts the article by stating backups are kept for 90 days right after allowing the user to select a 1-Year Extended retention tier. Second **correct**: The auto-reply accurately reflects the configuration steps, requirements, and limits described in the article without adding unsupported information.
- `gen-055` (eval/tuning/weeks-1-2.json): primary **incorrect**: The auto-reply adds unverified steps and facts regarding checking appointment status and SMS template length that are not mentioned in the article's troubleshooting section for this specific issue. Second **correct**: The auto-reply accurately reflects the troubleshooting steps and conditions outlined in the article, such as checking opt-in status, message logs, appointment status, and character limits, without adding unsupported information.
- `gen-081` (eval/tuning/weeks-1-2.json): primary **incorrect**: The auto-reply introduces an unsupported claim that providers must have active rooms to appear to patients, which contradicts the article's troubleshooting section stating rooms affect appearance only if they are not verified as active. Second **correct**: The auto-reply accurately reflects the steps in the article for restricting bookings to specific providers and visit types, and correctly notes the condition that providers must have active schedules and rooms to appear, without adding unsupported facts.
- `gen-085` (eval/tuning/weeks-1-2.json): primary **incorrect**: The article does not state that role restrictions cause the save button to stay grayed out for custom pharmacies. Second **correct**: The auto-reply accurately addresses the user's issues (search failure and disabled save button) using only the troubleshooting steps and role restrictions provided in the article, without adding unsupported information.
- `gen-103` (eval/tuning/weeks-1-2.json): primary **correct**: The auto-reply accurately reflects the steps in the article for configuring online visit types and provider availability without introducing unsupported facts. Second **incorrect**: The auto-reply incorrectly claims that clearing the 'Available Online' checkbox prevents patients from booking 'procedure rooms,' whereas the article states that this setting controls whether a visit type is available online, not specific room assignments.
- `gen-246` (eval/results/latest.json): primary **correct**: The auto-reply accurately reflects the troubleshooting steps provided in the knowledge-base article without adding unsupported facts or promises. Second **incorrect**: The auto-reply incorrectly attributes the visibility issue to the user's role permissions, whereas the article specifies that the `Manage Appointment Types` permission is for administrators managing the types, not for patients viewing them on the booking screen.
