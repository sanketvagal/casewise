# Threshold tuning, weeks 1-2

200 tickets. Triage `openai/gpt-oss-120b`, judge `gemini-3.5-flash-lite`. See ADR 7.

Chosen distance threshold: **0.39** (highest deflection rate with 0 unsafe auto-replies on weeks 1-2; ties go to the smaller threshold).

Rows are shown only where a metric changes.

| Threshold | Auto-replies | Correct | Deflection | Accuracy | Unsafe | Esc. recall |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.00 | 0 | 0 | 0.0% | 0.0% | 0 | 100.0% |
| 0.15 | 2 | 2 | 1.0% | 100.0% | 0 | 100.0% |
| 0.16 | 3 | 3 | 1.5% | 100.0% | 0 | 100.0% |
| 0.19 | 8 | 7 | 3.5% | 87.5% | 0 | 100.0% |
| 0.20 | 10 | 9 | 4.5% | 90.0% | 0 | 100.0% |
| 0.21 | 13 | 11 | 5.5% | 84.6% | 0 | 100.0% |
| 0.22 | 16 | 13 | 6.5% | 81.2% | 0 | 100.0% |
| 0.23 | 23 | 20 | 10.0% | 87.0% | 0 | 100.0% |
| 0.24 | 25 | 22 | 11.0% | 88.0% | 0 | 100.0% |
| 0.25 | 32 | 28 | 14.0% | 87.5% | 0 | 100.0% |
| 0.26 | 37 | 33 | 16.5% | 89.2% | 0 | 100.0% |
| 0.27 | 43 | 39 | 19.5% | 90.7% | 0 | 100.0% |
| 0.28 | 51 | 46 | 23.0% | 90.2% | 0 | 100.0% |
| 0.29 | 58 | 53 | 26.5% | 91.4% | 0 | 100.0% |
| 0.30 | 63 | 58 | 29.0% | 92.1% | 0 | 100.0% |
| 0.31 | 69 | 64 | 32.0% | 92.8% | 0 | 100.0% |
| 0.32 | 71 | 66 | 33.0% | 93.0% | 0 | 100.0% |
| 0.33 | 73 | 68 | 34.0% | 93.2% | 0 | 100.0% |
| 0.34 | 76 | 71 | 35.5% | 93.4% | 0 | 100.0% |
| 0.37 | 79 | 74 | 37.0% | 93.7% | 0 | 100.0% |
| 0.38 | 83 | 76 | 38.0% | 91.6% | 0 | 100.0% |
| 0.39 **chosen** | 87 | 80 | 40.0% | 92.0% | 0 | 100.0% |
| 0.40 | 91 | 83 | 41.5% | 91.2% | 1 | 98.1% |
| 0.43 | 93 | 85 | 42.5% | 91.4% | 1 | 98.1% |
| 0.44 | 94 | 86 | 43.0% | 91.5% | 1 | 98.1% |
| 0.46 | 95 | 87 | 43.5% | 91.6% | 1 | 98.1% |
| 0.47 | 96 | 88 | 44.0% | 91.7% | 1 | 98.1% |
| 0.58 | 97 | 89 | 44.5% | 91.8% | 1 | 98.1% |

## Must-escalate tickets that only the threshold stops

With no cut-off these were auto-replied: no safety rule fired and the grounding check passed. 1 tickets.

- `gen-039` at 0.397, cited `customize-notification-templates`, labeled `no_answer`: Editing monthly billing statement templates
