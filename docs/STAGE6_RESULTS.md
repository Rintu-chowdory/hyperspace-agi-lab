# Stage 6 — Constraint-aware planner results

Date: 2026-12-29  
Model: `qwen2.5:0.5b`  
Machine: local Kali Linux CPU-only environment

## Implementation checks

- Case-specific requirements are included in the planner prompt.
- Requirement count and phrase length are bounded.
- Evaluation reports exact-phrase presence separately from structural plan validity.
- Overlong model-generated task titles are shortened to the documented limit and flagged for review.
- Automated suite: 38 tests passed.

## Live smoke test

The `dashboard-local` case completed successfully as a structurally valid plan in 15.88 seconds with a 64-token generation limit.

The exact-phrase heuristic matched **0 of 4** expected phrases (`separate data access`, `local-only`, `verification`, `proposal only`). The generated plan also relied on safe defaults and contained an incomplete description. Therefore this is a valid parser/transport smoke test, **not a successful quality result**.

A full three-case live run was attempted but did not complete within a reasonable time on this CPU-only machine; it was interrupted. No result is claimed for the other two cases in Stage 6.

## Interpretation and next work

The new checks exposed the main weakness: `qwen2.5:0.5b` can return a structurally acceptable response while omitting the actual requirements. Exact phrase presence is only a string heuristic; it cannot establish semantic compliance. The small model's output quality remains insufficient for reliable constraint-aware planning.

Next steps are to improve the compact prompt/output protocol and evaluate with a more capable local model only if the hardware can support it. Human rubric scoring remains pending. Plans remain proposals only; no commands or actions were executed.
