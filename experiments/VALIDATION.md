# Stage 3 validation — Model-Based Reinforcement Learning

Generated from actual cached OpenAlex responses and measured local runs. No synthetic records were used for these rankings. Unit fixtures are synthetic and separate.

Validation timestamp: 2026-12-01T21:44:35.533298-05:00. Source snapshot date (UTC): 2026-12-02. The live retrieval took place December 1, 2026 America/New_York (December 2 UTC).

Final reproducible run: `experiments/verified_20261201_214433_343294_a`. Both separate-process runs made zero network calls; eight deterministic artifacts matched byte-for-byte. Wall times: [0.663389, 0.862169] seconds. summaries differ in timing/path/provenance counters by design.

## Actual retrieval

Scoped quoted title/abstract mixed search: 3 real requests, 5.486 seconds end-to-end, 230 records consumed, 30 duplicate records collapsed, 200 unique papers. The three first-page responses each contain up to 100 records; round-robin processing stops at 200 unique IDs. No verified key was used; cursor continuation is unit-tested, not live-tested.

Missing abstracts: 31; missing publication dates: 0; missing citation counts: 0. Emerging eligible: 36; reported complete-year growth available for 23 of them.

Earlier broad fulltext/terms run: 200 papers, 3 calls, 6.400 seconds. It ranked general RL/LLM papers highly and missed all four requested families; retained as retrieval-policy evidence, not silently discarded. The later query scopes text generically; no named-paper query or scoring bonus was used.

## Graph statistics

```json
{
  "retrieved_nodes": 200,
  "external_reference_nodes": 5182,
  "total_nodes": 5382,
  "edges": 8347,
  "internal_citation_edges": 500,
  "external_reference_edges": 7847,
  "reference_edge_coverage": 0.05990176111177668,
  "unique_reference_ids_without_metadata": 5182,
  "papers_missing_reference_field": 0,
  "papers_with_empty_reference_lists": 19,
  "weak_components_internal": 47,
  "isolates_internal": 45,
  "pagerank_sum": 0.9999999999999999,
  "pagerank_scope": "retrieved induced subgraph only",
  "pagerank_alpha": 0.85,
  "edge_direction": "citing_to_cited",
  "self_references_omitted": 0,
  "coverage_caveat": "Unreported references cannot be counted. These are observed outgoing references, not global citation coverage."
}
```

External reference nodes have only stable IDs, not fabricated titles or full reference lists. Coverage is observed-reference coverage only; global missing references cannot be counted.

## Family diagnostics

```json
{
  "PlaNet": [],
  "Dreamer": [
    {
      "id": "https://openalex.org/W7161562412",
      "title": "Mind Dreamer: Untethering Imagination via Active Causal Intervention on Latent Manifolds",
      "established_rank": 134,
      "emerging_rank": null,
      "match_kind": "ambiguous_name_only",
      "caveat": "Title-based diagnostic, not verified authorship/lineage."
    },
    {
      "id": "https://openalex.org/W7226001065",
      "title": "FOE-Dreamer: Deployment-Efficient Learning of Cyber Defense Policies in Operational Networks",
      "established_rank": 175,
      "emerging_rank": null,
      "match_kind": "ambiguous_name_only",
      "caveat": "Title-based diagnostic, not verified authorship/lineage."
    }
  ],
  "TD-MPC": [],
  "TD-MPC2": [
    {
      "id": "https://openalex.org/W4387964172",
      "title": "TD-MPC2: Scalable, Robust World Models for Continuous Control",
      "established_rank": 8,
      "emerging_rank": 1,
      "match_kind": "family_title_match",
      "caveat": "Title-based diagnostic, not verified authorship/lineage."
    }
  ]
}
```

Only TD-MPC2 is a confirmed title-family match in this sample. Name-only Dreamer matches are ambiguous, not confirmation of the canonical Dreamer line. PlaNet, original Dreamer and TD-MPC remain retrieval gaps. No ranking was adjusted to fix them.

## Top 10 Established Roots

| Rank | Paper | Citations | Score |
|---:|---|---:|---:|
| 1 | [Deep Reinforcement Learning in a Handful of Trials using Probabilistic Dynamics Models](https://openalex.org/W2805762288) | 1852 | 0.928554 |
| 2 | [Neural Network Dynamics for Model-Based Deep Reinforcement Learning with Model-Free Fine-Tuning](https://openalex.org/W2743381431) | 1318 | 0.852809 |
| 3 | [Autonomous helicopter control using reinforcement learning policy search methods](https://openalex.org/W2130105540) | 306 | 0.781171 |
| 4 | [Model-based Reinforcement Learning: A Survey](https://openalex.org/W3038822267) | 1267 | 0.745639 |
| 5 | [Model-Ensemble Trust-Region Policy Optimization](https://openalex.org/W2785389871) | 569 | 0.739821 |
| 6 | [When to Trust Your Model: Model-Based Policy Optimization](https://openalex.org/W2950624398) | 1118 | 0.736067 |
| 7 | [Deep visual foresight for planning robot motion](https://openalex.org/W2528489519) | 950 | 0.728405 |
| 8 | [TD-MPC2: Scalable, Robust World Models for Continuous Control](https://openalex.org/W4387964172) | 918 | 0.722336 |
| 9 | [Information theoretic MPC for model-based reinforcement learning](https://openalex.org/W2738778707) | 846 | 0.672319 |
| 10 | [Model-Based Reinforcement Learning for Atari](https://openalex.org/W2920362155) | 891 | 0.647811 |

## Top 10 Emerging Roots

| Rank | Paper | Citations | Score |
|---:|---|---:|---:|
| 1 | [TD-MPC2: Scalable, Robust World Models for Continuous Control](https://openalex.org/W4387964172) | 918 | 0.732775 |
| 2 | [SINDy-RL for interpretable and efficient model-based reinforcement learning](https://openalex.org/W4416793355) | 74 | 0.704737 |
| 3 | [Towards Practical World Model-based Reinforcement Learning for Vision-Language-Action Models](https://openalex.org/W7140205806) | 15 | 0.663625 |
| 4 | [iVideoGPT: Interactive VideoGPTs are Scalable World Models](https://openalex.org/W4415797250) | 259 | 0.657959 |
| 5 | [Model-based reinforcement learning for ultrasound-driven autonomous microrobots](https://openalex.org/W4411668692) | 75 | 0.646369 |
| 6 | [Comparative field deployment of model-based reinforcement learning and model predictive control for residential HVAC](https://openalex.org/W4414817025) | 9 | 0.630283 |
| 7 | [The Surprising Difficulty of Search in Model-Based Reinforcement Learning](https://openalex.org/W7126245698) | 9 | 0.616817 |
| 8 | [Laplacian Representations for Decision-Time Planning](https://openalex.org/W7127896706) | 7 | 0.594595 |
| 9 | [Using cognitive psychology to understand GPT-3](https://openalex.org/W4318919287) | 1154 | 0.583951 |
| 10 | [Model-based Reinforcement Learning: A Survey](https://openalex.org/W3038822267) | 1267 | 0.579910 |

## Tests and boundaries

See test_results.txt for exact test names, count, duration and exit status. Tests cover parsing, missingness, stable identifiers and transitive deduplication, edge direction with analytic PageRank, ranking arithmetic, date eligibility, growth semantics, cache integrity, secret-free URLs, offline misses, pagination and rate-limit/network errors. No expert-labelled scientific-quality evaluation has been performed.

Rankings are sample-dependent heuristic candidates. False topical matches and surveys remain; the Emerging list includes some imperfect topic matches. Five-year eligibility does not itself imply early discovery. Current cumulative counts and retrospective yearly incidence are not a historical backtest. LLM semantic analysis, MCP wrappers, providers, dashboard, Docker and evaluation harness are Stage 4 interfaces only.

Reproduce from repository root: `.venv/bin/python scripts/validate.py`. It creates fresh output directories, reruns all tests and verifies byte identity without network. For live retrieval and one-shot offline CLI commands, see README.md.
