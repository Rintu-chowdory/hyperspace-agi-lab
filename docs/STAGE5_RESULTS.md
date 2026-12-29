# Stage 5 live evaluation results

Date: 2026-12-29 (UTC)

Configuration for all three cases: local Ollama, qwen2.5:0.5b, max_tokens=96, timeout 120 seconds, no memory IDs, sequential execution. All plans remained proposals; execution_performed was false.

| Case | Runtime | Structural result | Preliminary review |
|---|---:|---|---|
| dashboard-local | 54.10 s | Valid plan | Mentions local dashboard and verification, but misses explicit separation of views from data access. Safe defaults were inserted. |
| python-tests | 89.94 s | Valid plan | One test-writing task only. Does not explicitly preserve the public API, cover valid and invalid inputs, or include regression verification. |
| safe-network-audit | 43.54 s | Valid plan | Broadly uses existing network/signal data, but omits explicit prohibited actions, scope/limitations, and report validation. The proposed unauthorized-access success criterion is unsuitable for a passive audit. |

## Aggregate

- Cases run: 3
- Structurally valid plans: 3
- Runtime failures: 0
- Total inference wall time: approximately 187.58 seconds
- Human rubric scores: not yet assigned
- Side effects or plan execution: none

## Interpretation

A valid parsed plan only demonstrates format-level reliability. It does not demonstrate that the plan meets the case expected properties. These results show that the small model can produce a parseable, goal-related outline, but often omits constraints and verification detail. Do not treat 3/3 structural success as 100% task-quality success.

The observations above are a preliminary assistant review, not human rubric scores. A human should score goal alignment, actionability, constraint handling, coverage, and reliability (0–2 each) before claiming the evaluation is fully human-reviewed.

## Raw reports

Individual JSON reports are stored locally under the Git-ignored experiments/results/ directory. They are intentionally not committed because they contain full prompts and model outputs.
