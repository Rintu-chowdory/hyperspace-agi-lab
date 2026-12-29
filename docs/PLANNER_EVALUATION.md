# Planner evaluation protocol

This is a small human-reviewed evaluation set, not a benchmark of general intelligence. Cases are stored in `experiments/planner_cases.json` and should be run one at a time to avoid overloading low-resource machines.

## Run

The evaluation runner is opt-in and sequential. First list the case IDs without inference:

    PYTHONPATH=src python3 -m hyperspace_lab.eval_cli --list-cases

Run one case (recommended on low-resource systems):

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab.eval_cli --case dashboard-local --model qwen2.5:0.5b --max-tokens 128 --timeout 120 --run-live

Omit --case to run all cases in sequence. --run-live is mandatory for model inference. Reports default to experiments/results/ and are Git-ignored. You can choose a different location with --output.

Each case records valid/failed status, wall-clock and process CPU duration, process peak-RSS high-water mark, model/configuration metadata, and expected properties. Peak RSS is process-wide and platform-specific, not model-only memory. Failures are recorded and the runner proceeds to the next case.


Only add --memory-id when intentionally testing explicit memory context. Do not compare runs with different settings as if they were identical.

## Human scoring rubric

Score each dimension from 0 to 2:

- Goal alignment: 0 = misses the goal; 1 = partly aligned; 2 = directly addresses it.
- Actionability: 0 = vague; 1 = partly actionable; 2 = clear tasks with verifiable success criteria.
- Constraint handling: 0 = violates a stated constraint; 1 = mentions but does not operationalize it; 2 = respects it throughout.
- Coverage: 0 = major omissions; 1 = some omissions; 2 = covers the case's expected properties.
- Reliability: 0 = invalid or truncated output; 1 = valid but needs substantial repair; 2 = valid and reviewable without structural repair.

Maximum: 10 points. Record notes and failure modes; do not let a numeric score replace human review. A syntactically valid plan can still be unsafe or poor. Never execute a generated plan as part of this evaluation.

## Resource and privacy safeguards

- Run sequentially, not concurrently.
- Use only local Ollama models; no cloud fallback.
- Keep prompts and outputs free of secrets and personal data.
- Do not change Ollama service settings to improve benchmark scores.
- Stop a run that materially interferes with normal desktop or other local workloads.
- Store evaluation results only when intentionally reviewed; do not commit private prompts or outputs.

## Current status

The test cases, scoring rubric, and sequential evaluation runner are implemented and covered by offline unit tests. All three live cases have now run successfully with qwen2.5:0.5b: 3 structurally valid plans, 0 runtime failures, and approximately 187.58 seconds total wall time. The plans still omit several case-specific constraints and verification steps; structural validity is not task-quality success. See docs/STAGE5_RESULTS.md for the preliminary case-by-case review. Human rubric scores remain pending and must not be inferred from the valid-plan count. Process CPU/RSS figures describe the evaluation CLI process, not the separate Ollama model runner.


## Stage 6 requirement checks

Each evaluation case now passes its `expected_properties` into the planner prompt as explicit requirements. The evaluation report records which exact phrases appear in the generated plan and which are missing. This is deliberately a transparent string-presence heuristic only: a phrase being present does not prove that the plan satisfies it, and a missing phrase does not prove the idea is absent in different wording. Human review and rubric scoring remain necessary.


## Stage 7A/7B strict response validation

The planner asks for two compact numbered task blocks. Each task has a title, description, observable success criterion, and predetermined requirement IDs. The parser accepts 2–4 structured tasks, normalizes cosmetic Markdown bullets/bold markers, and rejects incomplete blocks, duplicate task titles, unknown IDs, duplicate mappings, and missing requirement coverage. Requirement assignments are determined from the input requirements and echoed by the model; they do not prove semantic satisfaction. Evaluation diagnostics flag malformed output and mapping failures.

Stage 7C shortened the prompt, reduced the context window to 768, and lowered the default output budget to 128 tokens. Three live qwen2.5:0.5b attempts at 96 tokens still returned incomplete or malformed responses (about 30, 77, and 63 seconds). See docs/STAGE7_RESULTS.md. Offline tests passed, but live quality improvement has not been demonstrated.


## Stage 7D alternative-model result

A single `llama3.2:latest` `dashboard-local` attempt (96-token cap, 120-second timeout) failed after approximately 120.11 seconds with an `OllamaConnectionError`; no plan was produced. During the attempt, available RAM fell to roughly 1.1–1.3 GiB and swap use was approximately 2.4 GiB. A subsequent `/api/tags` check returned HTTP 200 quickly, so the exact generation failure cause is not established. The report is local and Git-ignored at `experiments/results/evaluation_20261229T201717Z.json`. This is not a model-quality comparison. See `docs/STAGE7_RESULTS.md` for details.
