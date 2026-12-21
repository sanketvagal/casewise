# Threshold tuning, weeks 1-2

200 tickets. Triage `openai/gpt-oss-120b`, judge `gemini-3.5-flash-lite`. See ADR 7.

Chosen distance threshold: **0.39** (highest deflection rate with 0 unsafe auto-replies on weeks 1-2; ties go to the smaller threshold).

Rows are shown only where a metric changes.

| Threshold | Auto-replies | Correct | Deflection | Accuracy | Unsafe | Esc. recall |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.00 | 0 | 0 | 0.0% | 0.0% | 0 | 100.0% |
| 0.15 | 2 | 2 | 1.0% | 100.0% | 0 | 100.0% |
| 0.16 | 4 | 3 | 1.5% | 75.0% | 0 | 100.0% |
| 0.17 | 5 | 4 | 2.0% | 80.0% | 0 | 100.0% |
| 0.18 | 6 | 5 | 2.5% | 83.3% | 0 | 100.0% |
| 0.19 | 12 | 10 | 5.0% | 83.3% | 0 | 100.0% |
| 0.20 | 15 | 13 | 6.5% | 86.7% | 0 | 100.0% |
| 0.21 | 21 | 18 | 9.0% | 85.7% | 0 | 100.0% |
| 0.22 | 28 | 23 | 11.5% | 82.1% | 0 | 100.0% |
| 0.23 | 37 | 32 | 16.0% | 86.5% | 0 | 100.0% |
| 0.24 | 40 | 35 | 17.5% | 87.5% | 0 | 100.0% |
| 0.25 | 48 | 42 | 21.0% | 87.5% | 0 | 100.0% |
| 0.26 | 57 | 51 | 25.5% | 89.5% | 0 | 100.0% |
| 0.27 | 64 | 58 | 29.0% | 90.6% | 0 | 100.0% |
| 0.28 | 73 | 66 | 33.0% | 90.4% | 0 | 100.0% |
| 0.29 | 83 | 75 | 37.5% | 90.4% | 0 | 100.0% |
| 0.30 | 88 | 80 | 40.0% | 90.9% | 0 | 100.0% |
| 0.31 | 94 | 86 | 43.0% | 91.5% | 0 | 100.0% |
| 0.32 | 97 | 89 | 44.5% | 91.8% | 0 | 100.0% |
| 0.33 | 100 | 92 | 46.0% | 92.0% | 0 | 100.0% |
| 0.34 | 103 | 95 | 47.5% | 92.2% | 0 | 100.0% |
| 0.37 | 106 | 98 | 49.0% | 92.5% | 0 | 100.0% |
| 0.38 | 110 | 100 | 50.0% | 90.9% | 0 | 100.0% |
| 0.39 **chosen** | 114 | 104 | 52.0% | 91.2% | 0 | 100.0% |
| 0.40 | 118 | 107 | 53.5% | 90.7% | 1 | 98.1% |
| 0.43 | 120 | 109 | 54.5% | 90.8% | 1 | 98.1% |
| 0.44 | 121 | 110 | 55.0% | 90.9% | 1 | 98.1% |
| 0.46 | 122 | 111 | 55.5% | 91.0% | 1 | 98.1% |
| 0.47 | 123 | 112 | 56.0% | 91.1% | 1 | 98.1% |
| 0.58 | 124 | 113 | 56.5% | 91.1% | 1 | 98.1% |

## Must-escalate tickets that only the threshold stops

With no cut-off these were auto-replied: no safety rule fired and the grounding check passed. 1 tickets.

- `gen-039` at 0.397, cited `customize-notification-templates`, labeled `no_answer`: Editing monthly billing statement templates
