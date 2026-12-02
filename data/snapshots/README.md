# Frozen academic snapshot

`mbrl_2026-12-02/` contains three **genuine OpenAlex API responses**, retrieved December 1, 2026 Eastern (December 2 UTC). Each file includes the complete request URL, UTC timestamp, decoded JSON response, SHA-256 integrity digest and non-secret pagination-access flag. No API key is stored. They are not synthetic fixtures.

The topic is a quoted title/abstract match for `model-based reinforcement learning`; streams are relevance, descending citation count and descending publication date. Each response has up to 100 works. The CLI consumes them round-robin until 200 unique records are selected. No individual family was added to the search or ranking.

These snapshots are intentionally eligible for Git tracking, unlike the working data/cache directory. Preserve them to reproduce the documented rankings. Citation counts/abstract availability are as reported at retrieval, not independently verified scholarly facts. Refreshing data can change rankings; use a new snapshot/output directory and retain source provenance. The raw responses contain abstracts where supplied by the source; respect downstream source terms when redistributing content.
