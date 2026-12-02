# Experiment evidence

- `mbrl_live/`: sandbox-network failure, zero retrieved records; not an academic result.
- `mbrl_live_authorized/`: genuine broad fulltext/terms query; retained to expose poor topic precision.
- `mbrl_scoped/`: genuine quoted title/abstract retrieval, 200 unique papers, three live requests. No family bonuses.
- `verified_*/`: final-code independent offline processes created by scripts/validate.py.
- `reproducibility.json`: pointers to the latest two verified runs, matching artifact hashes, source-code hashes and measured wall times.
- `test_results.txt`: actual unit-test output.
- `VALIDATION.md`: generated detailed report including top tens, coverage and family gaps.

Generated run directories are ignored by Git to avoid repeated large graph/cache copies. The genuine snapshot in data/snapshots is trackable. The trackable retrieval_receipts.json preserves both original live summaries for scripts/validate.py, so the script also works after a fresh clone without the ignored generated directories. To share a complete validation history, archive the live experiment folders with their summaries. Offline CLI operation only needs the frozen snapshot, not the older runs.
