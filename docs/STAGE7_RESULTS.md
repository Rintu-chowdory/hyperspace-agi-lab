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
- Stage 7A initially used model-reported requirement mappings; Stage 7C changed this to deterministic assignments from the input list, echoed by the model. Neither approach proves semantic satisfaction.
- Increased planner/evaluation default output budget from 96 to 192 tokens to allow the required multi-task response. The cap remains bounded and configurable.
- Plans remain proposals only; no task execution, shell access, file mutation, or external actions were added.

Offline verification: 45 tests passed; compile check passed.

The first live evaluation attempt using the new protocol (qwen2.5:0.5b, 192 max tokens) timed out after 120 seconds. Ollama logged HTTP 500 after 2 minutes. The evaluation recorded one failed case and no plan. This is a local inference/runtime limitation, not a planner-quality result. The report remains local at experiments/results/evaluation_20261229T195519Z.json. No service configuration was changed.


## Stage 7C — compact protocol and performance/quality comparison

### Changes

- Reduced the planner prompt to a compact eight-line, two-task protocol.
- Each task requests a short title, one concrete action, one observable check/artifact, and requirement IDs.
- Requirement IDs are assigned deterministically from the input list across the two tasks. The model is asked to copy those assignments; this removes the need for the small model to invent or distribute IDs. The mapping is not semantic proof.
- Reduced the planner context window from 1024 to 768 tokens and lowered the default generation budget from 192 to 128 tokens. The live comparison below used an explicit 96-token cap.
- The parser now normalizes cosmetic Markdown bullets/bold wrappers but still rejects missing task fields, incomplete task counts, and invalid requirement coverage.
- Parse failures retain a bounded 1,200-character model-response excerpt and inference duration in the local evaluation report. This makes malformed generations diagnosable without saving full prompts or responses.
- No Ollama service settings were changed and no models were downloaded.

### Live comparison on qwen2.5:0.5b

| Attempt | Output budget | Inference time | Result |
|---|---:|---:|---|
| Stage 7A strict protocol | 192 tokens | Timed out at 120 s | No plan |
| Stage 7C compact prompt, first run | 96 tokens | 29.7 s | Markdown output stopped during task 1 |
| Stage 7C compact prompt, second run | 96 tokens | 76.6 s | Two tasks, but missing requirement coverage and unusable success criteria |
| Stage 7C compact prompt, final run | 96 tokens | 62.6 s | Model echoed the goal/requirement input instead of producing task blocks |

All three Stage 7C runs returned HTTP 200 from Ollama; the failures were malformed/incomplete model output, not endpoint unavailability. None produced an accepted plan. The Stage 6 one-task smoke test (15.88 s, 64-token cap) is not an apples-to-apples quality comparison because it used the earlier permissive protocol and accepted fallback output.

### Conclusion

The smaller prompt and context reduce the generation budget, but they do not make qwen2.5:0.5b reliably follow the required planning format on this two-core CPU. The strict parser correctly refuses the outputs. No semantic quality score or improvement is claimed. A larger installed model (llama3.2:latest) has not been benchmarked because the machine has limited RAM headroom and CPU capacity; testing it could cause heavy swapping and long delays. The next sensible step is to review available hardware headroom and decide whether to test that existing model in one carefully bounded run, or keep the planner as an offline-tested prototype.
