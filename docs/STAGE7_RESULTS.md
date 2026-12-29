# Stage 7 — Planner quality diagnostics

## Changes implemented

- Revised the compact planner prompt to request actionable descriptions and checkable success criteria, rather than forcing every value into six words.
- Added deterministic evaluation diagnostics for safe defaults/truncation, potentially vague success criteria, and missing exact requirement phrases.
- Kept the diagnostics explicitly separate from semantic validation and human scoring. A phrase match is not proof that a requirement was understood or satisfied.
- Added regression coverage for the revised prompt and quality diagnostics.

## Automated verification

- `python3 -m compileall -q src tests`: passed.
- `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 39 tests passed.
- `git diff --check`: passed.

## Local Ollama availability check

- Ollama service was active and its API at `http://172.17.0.1:11434` returned HTTP 200 for `/api/tags`.
- The service was not listening on `127.0.0.1:11434`; the project uses the correct bridge address.
- Earlier generation requests in the service log included HTTP 500 responses and long runtimes. At the time of diagnosis, system load was high and an unrelated package/dependency installation was active. This is a plausible contributor, not a confirmed root cause.
- A minimal `qwen2.5:0.5b` generation request subsequently succeeded: HTTP 200 in 14.48 seconds and returned the expected `LOCAL_INFERENCE_OK` response.
- No Ollama service configuration was changed, and no model was downloaded.

## Revised-prompt live smoke test

One `dashboard-local` evaluation was completed on 2026-12-29 using `qwen2.5:0.5b`, 64 max tokens, and a 120-second timeout.

- Result: 1 structurally valid plan, 0 runtime failures.
- Wall time: approximately 79.97 seconds.
- Exact requirement phrases matched: 0 of 4 (`separate data access`, `local-only`, `verification`, `proposal only`).
- The planner used safe defaults/truncation and produced only one generic task (`Review proposed goal`) with a generic success criterion.
- Diagnostics flagged fallback/truncation, potentially vague success criteria, and missing requirement phrases.
- No semantic score was assigned; human review remains required.
- The local report is `experiments/results/evaluation_20261229T194504Z.json` and remains ignored by Git because it contains prompt/model output.

This confirms the endpoint can generate locally, but it does **not** demonstrate improved planning quality. The output remains inadequate for the dashboard goal. The earlier failed live attempt was an availability failure; this later run supersedes it as the current smoke-test result.

## Current conclusion

Stage 7 code and offline tests are implemented, and one live smoke test has now completed. The revised prompt did not produce a useful plan on the current small model in this run. Next, manually compare this result with the Stage 6 baseline, then investigate a more reliable bounded output protocol or a multi-pass approach before spending time on another full evaluation. Do not interpret deterministic flags or exact-phrase checks as semantic quality scores, and do not claim AGI/ASI capability.

## Stage 7A + 7B — strict task protocol and deterministic validation

Implemented after the initial Stage 7 smoke test:

- Replaced the one-task/fallback-friendly labeled format with a strict format containing 2–4 consecutively numbered task blocks.
- Each task must include a title, concrete description, observable success criterion, and a COVERS_n requirement-ID list.
- Requirements are assigned stable IDs (R1, R2, ...). The parser rejects unknown IDs, missing coverage, duplicate mappings, and duplicate task titles.
- Removed silent safe-default generation from the labeled parser. Missing task blocks or fields now fail closed with PlanningError.
- JSON responses are subject to the same 2–4 task and requirement-coverage checks.
- Added deterministic evaluation flags for out-of-range task counts, duplicate task titles, and invalid/missing requirement mappings.
- Requirement-ID mapping is explicitly model-reported metadata, not proof that the content semantically satisfies the requirement.
- Increased planner/evaluation default output budget from 96 to 192 tokens to allow the required multi-task response. The cap remains bounded and configurable.
- Plans remain proposals only; no task execution, shell access, file mutation, or external actions were added.

Offline verification: 45 tests passed; compile check passed.

The first live evaluation attempt using the new protocol (qwen2.5:0.5b, 192 max tokens) timed out after 120 seconds. Ollama logged HTTP 500 after 2 minutes. The evaluation recorded one failed case and no plan. This is a local inference/runtime limitation, not a planner-quality result. The report remains local at experiments/results/evaluation_20261229T195519Z.json. No service configuration was changed.
