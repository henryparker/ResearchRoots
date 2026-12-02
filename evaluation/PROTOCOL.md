# ResearchRoots Stage 4 evaluation protocol v1.0

This is a **new ResearchRoots-specific evaluation**, not the original Week 11 harness. No Week 11 files/results were found in accessible course/Desktop/Documents paths searched on December 1, 2026. Provide the genuine path if available; preserve its protocol before comparing results.

`cases.json` contains 24 cases, frozen with `cases.sha256` before any agent-suite/model evaluation. The model receives only the query and public tool descriptions—not expected tool names/flags from the hidden acceptance fields, answers or scores. Some queries explicitly request a named tool, so this is a small, partly guided diagnostic suite, not a robust benchmark of autonomous tool selection.

- 12 actual MCP protocol cases test retrieval, all six tools, output schemas, bounded results, missing paper/abstract behavior, invalid arguments and citation direction against the genuine snapshot.
- 12 agent cases test native tool selection/arguments, contribution analysis, schema validity, exact evidence quotes, citation output, requested abstention and missing information.
- Test IDs/reference paper IDs are in the harness only. Generic mock behavior parses the user query and abstains from semantic judgment; it does not read case expectations. No numerical ranking is adjusted for tests.

## Acceptance and metrics

Protocol success: expected error status, advertised output schema validity, minimum/maximum item bounds and correct recorded citation direction. These are software checks, independent of any LLM.

Agent task success: required tool selected with schema-valid arguments; accepted structured final output; quotes match delivered fields; verified citation edges were delivered by tools; requested assessment/relationship/abstention conditions met. A required substantive analysis cannot pass by always abstaining. The task pass denominator is the 12 agent cases, **not 24**. Protocol successes are reported separately.

Valid tool-call rate = schema-valid proposed tool calls / all proposed tool calls. A validly formed query for an unknown paper can still return a tool error; that is not a schema failure. Structured validity reports accepted final answers after at most one repair; rejected-attempt counters are also saved. Error rate = cases without an accepted final answer / agent cases. Timeout rate = cases ending in timeout / agent cases; underlying retry events are logged separately.

Input/output counts are provider-reported, not character estimates. Gemini thinking tokens/raw usage and modelVersion are retained separately; output_token count alone must not be treated as a complete cost bill when thinking is used. Missing counts remain null. Nonstreaming adapters measure complete-response latency and task wall time; TTFT remains null because first-token arrival is not observed. Mock timings measure software/MCP overhead only.

Unsupported quoted spans/citation directions are checked automatically. **Unsupported factual claims, correct contribution category, methodological novelty and foundational significance require human review and remain null/pending.** Passing quote checks does not prove the summary is entailed or scientifically correct.

## Real-model comparison and human review

Run identical frozen cases and inference settings for Gemini and local Qwen only after access and free-only operation are confirmed. Report each provider separately; disable fallback for primary-vs-fallback model ablation. Mixed-provider runs are operational failover evidence, not an isolated model comparison. Keep raw traces, versions/digests, prompt/source hashes and errors. Compare task and call rates, schema validity, latency, usage, uncertainty and failure modes; do not compare mock scores to real-model quality.

Human reviewers should inspect every case's source text, assessment category, novelty/foundational arguments, evidence limitations and technical-vs-citation relationship labels. Record reviewer/date, per-claim supported/unsupported/uncertain decisions and disagreements using human_review_template.json; do not fill these automatically.

No high score threshold is imposed after observing outputs. Changing cases/criteria requires a new version/hash and separate report. External benchmarks are not substituted for these task results, and neither this new suite nor mock output is labeled as Week 11 evidence.
