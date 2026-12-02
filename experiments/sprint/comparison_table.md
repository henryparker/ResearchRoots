| Metric | Accepted Qwen baseline | Separate compact mode |
|---|---:|---:|
| Frozen task pass | 2/12 | 11/12 |
| Requested non-abstained semantic tasks | 0/6 | 5/6 |
| Accepted structured/evidence-valid output | 4/12 | 12/12 |
| Accepted outputs abstaining | 4/4 | 5/12 |
| Mean / p95 task seconds | 63.893 / 124.477 | 5.664 / 13.475 |
| Input / output tokens, full 12-case run | 92822 / 14347 | 1751 / 788 |
| Model calls total / per task | 36 / 3.000 | 5 / 0.417 |
| Valid tool argument schemas | 12/12 model-selected | 25/25 deterministic workflow calls |
| Degraded numerical-only results counted as semantic success | 0 | 0 |
