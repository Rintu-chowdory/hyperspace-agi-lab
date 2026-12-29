# Planner evaluation protocol

This is a small human-reviewed evaluation set, not a benchmark of general intelligence. Cases are stored in `experiments/planner_cases.json` and should be run one at a time to avoid overloading low-resource machines.

## Run

From the repository root, select one goal from the JSON file and run:

```bash
OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab.plan_cli \
  --goal "<paste one case goal here>" --model qwen2.5:0.5b --max-tokens 96 --timeout 120 --json
```

Only add `--memory-id` when intentionally testing explicit memory context. Record the model, token limit, wall-clock time, whether valid JSON was returned, and whether the plan met each case's expected properties. Do not compare runs with different settings as if they were identical.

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

The test cases and scoring rubric are prepared. A live planner smoke test using `qwen2.5:0.5b` and explicit memory ID 1 succeeded in about 69 seconds; the result used safe defaults for missing fields and was marked for human review. No quality scores are claimed until the evaluation cases have been run and reviewed. Stage 5 remains in progress.
