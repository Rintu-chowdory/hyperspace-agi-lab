# Hyperspace AGI Lab

A local-first research project exploring practical building blocks of general-purpose AI systems: reasoning, persistent memory, planning, tool-use boundaries, and measurable learning.

**This is an independent research and engineering project.** It is not an official HyperspaceAI project, does not implement AGI, and makes no claim to be AGI or ASI.

## Research principles

- **Local-first:** use locally hosted models (initially Ollama) for inference.
- **Small and measurable:** begin with compact experiments that fit modest CPU/RAM limits.
- **Human control:** no command execution, file changes, network actions, or external messages without explicit approval.
- **Privacy by default:** keep prompts, memory databases, logs, and model weights out of Git.
- **Reproducibility:** record experiment configuration, model identifier, metrics, and limitations.
- **No network participation by default:** no P2P agent, proxy, relay, or distributed compute service is enabled by this project.

## Implemented components

1. **Inference adapter** — bounded requests to an explicitly local Ollama endpoint.
2. **Persistent memory** — SQLite storage with explicit save, search, list, inspect, export, and delete commands.
3. **Explicit memory context** — selected memory IDs can be included in one inference request; nothing is loaded automatically.
4. **Read-only planner** — asks the local model for a bounded, validated JSON plan; proposals are never executed.
5. **Research evaluation runner** — sequential, opt-in local runs with latency/resource metadata, human-review scoring fields, and transparent exact-phrase requirement checks.
6. **Safety layer** — refuses public model endpoints and keeps model-generated content out of command execution.
7. **Local HTTP API (Stage 8 foundation)** — loopback-only health/status, read-only memory access, and validated proposal-only planner requests.

## Current status

**Stages 1–5 (read-only planning and evaluation infrastructure) are implemented and tested.** The Ollama adapter has passed offline and live smoke tests. The SQLite memory store has automated tests for persistence, isolation, export, deletion, and database permissions. Inference includes saved memories only when their IDs are explicitly supplied. Stage 5 includes three documented planning cases and a sequential evaluation CLI. All three cases have completed Stage 5 live runs (3 structurally valid plans, 0 runtime failures). Stage 6 passes case-specific requirements into the planner and reports exact-phrase presence separately; this heuristic is not semantic validation. Stage 6 adds requirement-aware prompts and exact-phrase heuristic checks. Its dashboard smoke test was structurally valid but matched 0/4 required phrases; the full three-case run did not complete on this CPU-only machine. See docs/STAGE5_RESULTS.md, docs/STAGE6_RESULTS.md, and docs/STAGE7_RESULTS.md.

## Run the offline tests

    PYTHONPATH=src python3 -m unittest discover -s tests -v

## Run one bounded local prompt

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab --prompt "Explain what a hypothesis is in machine learning." --model qwen2.5:0.5b --max-tokens 96

To explicitly add saved memory #1 to a single inference request, append `--memory-id 1`. You can select multiple memories by repeating the option, for example `--memory-id 1 --memory-id 3`. Without this option, no stored memories are loaded.


## Create a read-only plan

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab.plan_cli --goal "Build a local research dashboard" --model qwen2.5:0.5b --max-tokens 128

Include selected memory only by repeating `--memory-id`, and add `--json` for machine-readable output. The planner requires 2–4 numbered task blocks, concrete descriptions, observable success criteria, and requirement-ID mappings; incomplete output is rejected rather than filled with defaults; `--json` controls the final CLI output, not the model response format. CPU-friendly inference settings are applied per request. Plans are proposals only: the planner does not run commands, edit files, or take external actions. Review every plan before acting on it. See [the planner evaluation protocol](docs/PLANNER_EVALUATION.md) for repeatable test cases and a human scoring rubric.

## Evaluate planner cases (Stage 5)

List the documented cases without running a model:

    PYTHONPATH=src python3 -m hyperspace_lab.eval_cli --list-cases

Run one case at a time; live local inference requires the explicit --run-live flag:

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab.eval_cli --case dashboard-local --model qwen2.5:0.5b --max-tokens 128 --timeout 120 --run-live

Omit --case to run the full set sequentially. Reports are written under experiments/results/, which is Git-ignored because reports contain prompts and model output. Each report records validity, wall/CPU duration, process peak-RSS metadata, model settings, and expected properties for human review. No automatic semantic score is claimed. See docs/PLANNER_EVALUATION.md.

## Manage local memory

    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli save "Research goal: local-first cognitive AI." --tags research,goal
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli list
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli search "local-first"
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli export --output ./memory-export.json

Memory databases and exported files are owner-only where POSIX permissions are supported, but are not encrypted. Do not store credentials or highly sensitive information. See docs/LOCAL_SETUP.md for all memory operations and endpoint restrictions. The default SQLite database is outside this repository under the current user's local application data directory.

## Upstream research

This project studies ideas and published materials from HyperspaceAI/agi (https://github.com/hyperspaceai/agi). That upstream repository is separate and remains the work of its respective contributors. No upstream source code is copied into this repository.

## Responsible research

This project is an educational experiment. Passing a benchmark or combining agents, memory, and planning does not establish human-level general intelligence. Results must include limitations and reproducible test conditions.

### Stage 7 status

Stage 7A/7B added fail-closed task validation. Stage 7C shortened the prompt, lowered the default output budget to 128 tokens, reduced context to 768 tokens, assigned requirement IDs deterministically, normalized cosmetic Markdown wrappers, and captured bounded response excerpts on parse failures. The offline suite passes (48 tests). Three compact-protocol live attempts still produced incomplete or malformed output on qwen2.5:0.5b; no live quality improvement is claimed. See docs/STAGE7_RESULTS.md.


## Local HTTP API (Stage 8)

Start the loopback-only API in the foreground:

    PYTHONPATH=src python3 -m hyperspace_lab.api_cli --host 127.0.0.1 --port 8765

Available endpoints include `GET /health`, `GET /api/status`, read-only memory list/search/detail endpoints, and `POST /api/plans` for validated proposals. Planner memory context is opt-in through explicit memory IDs. The API rejects public bind addresses and does not execute plans. See [the API contract and safety limits](docs/API.md).


The loopback-only local API also provides redacted, read-only evaluation history endpoints. They omit goals, prompts, plans, model excerpts, and raw report contents. See docs/API.md.

Stage 8C hardens the local API with structured JSON errors, strict request validation, explicit HTTP method handling, and no cross-origin CORS access.
