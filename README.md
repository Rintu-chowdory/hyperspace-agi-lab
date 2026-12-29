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
2. **Persistent memory** — SQLite storage with explicit save, search, explainable ranked retrieval, list, inspect, version history, restore, export, and delete commands.
3. **Explicit memory context** — selected memory IDs can be included in one inference request; nothing is loaded automatically.
4. **Read-only planner** — asks the local model for a bounded, validated JSON plan; proposals are never executed.
5. **Research evaluation runner** — sequential, opt-in local runs with latency/resource metadata, human-review scoring fields, and transparent exact-phrase requirement checks.
6. **Safety layer** — refuses public model endpoints and keeps model-generated content out of command execution.
7. **Local HTTP API** — loopback-only health/status, read-only memory access, redacted evaluation history, and validated proposal-only planner requests.
8. **Research dashboard (Stages 9–12D)** — a responsive, same-origin local web console for runtime health, planner proposals, redacted evaluation metrics, memory editing/version history, explainable search diagnostics, persistent research-goal/experiment tracking, evidence links from selected local evaluation cases, approval-gated suggestions grounded in explicitly selected saved memories, and local progress reports combining linked evidence with browser-local human feedback.

## Current status

**Stage 12 — Adaptive Research Intelligence:** Stage 12A adds persistent goals and experiment records. Stage 12B lets you link an experiment to selected cases from an existing local evaluation report and inspect transparent, read-only evidence summaries. Stage 12C proposes bounded follow-up experiments using only memory IDs explicitly selected by the user; its lexical ranking is a heuristic, not semantic understanding. Stage 12D generates a browser-local research progress report combining goal/experiment records, linked evaluation evidence, and matching browser-local human reviews. Repeated note terms are lexical counts, not sentiment analysis. Reports are descriptive, not hypothesis verdicts, and can be exported as Markdown. No experiment is run automatically. See [Stage 12 results](docs/STAGE12_RESULTS.md).


**Stage 9 — Research Dashboard:** the first local dashboard implementation is now included. It provides:

- **Live API health and system status** — connection state, project/API version, loopback boundary, memory count, and evaluation count.
- **Evaluation history and experiment metrics** — browse redacted reports, case status, elapsed time, requirement-check signals, and compare recent structural outcomes with lightweight charts.
- **Human review workflow** — assign a 0–10 quality score and add notes for each evaluation case. These annotations stay in browser storage on that device and do not alter source reports or sync to other devices.
- **Planner interface** — submit a goal to the local planner, choose model/output limits, add requirements, and explicitly select saved memory IDs. Results are proposals only.
- **Memory browser and search** — view, edit, and restore local memory versions; ranked searches show heuristic relevance points, matched fields/terms, and content/tag coverage.
- **Model and inference information** — select the configured local model and inspect the inference duration returned by a planner request.
- **Human-control boundary** — clear indication that no plan is executed by the dashboard.
- **Local privacy and security** — same-origin API calls, no analytics or third-party assets, restrictive content-security policy, and loopback-only serving.

Start the combined dashboard and API with:

    PYTHONPATH=src python3 -m hyperspace_lab.api_cli --host 127.0.0.1 --port 8766

Then open **http://127.0.0.1:8766/** on the Kali machine. The dashboard uses the same local API origin; do not expose this service through a public tunnel, reverse proxy, or port forwarding. Planner submissions invoke local inference and can be slow on CPU-only hardware. The dashboard does not trigger inference until you submit a goal.


The inference, memory, planning, evaluation, and loopback API foundations are implemented. Stage 5 completed three sequential live evaluation cases (three structurally valid plans, zero runtime failures). Stage 6's exact-phrase checks are diagnostic heuristics, not semantic validation; its live smoke test matched 0/4 required phrases. Stage 7's compact planner protocol and alternative-model benchmark remain inconclusive on this CPU-limited machine; no live planner-quality improvement is claimed. Stage 8 added and hardened the local API. Stage 9 adds the first dashboard implementation. Stage 11 adds versioned memory and explainable retrieval. Stage 12 adds persistent research goals, experiment records, links to selected evaluation evidence, and approval-gated suggestions grounded in explicitly selected memories. See the stage-specific reports in `docs/` for evidence and limitations.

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
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli explain "local-first research"
    PYTHONPATH=src python3 -m hyperspace_lab.memory_cli export --output ./memory-export.json

Memory databases and exported files are owner-only where POSIX permissions are supported, but are not encrypted. Do not store credentials or highly sensitive information. The explain command shows lexical score components; these are not semantic similarity or probabilities. See docs/LOCAL_SETUP.md for all memory operations and endpoint restrictions. The default SQLite database is outside this repository under the current user's local application data directory.

## Upstream research

This project studies ideas and published materials from HyperspaceAI/agi (https://github.com/hyperspaceai/agi). That upstream repository is separate and remains the work of its respective contributors. No upstream source code is copied into this repository.

## Responsible research

This project is an educational experiment. Passing a benchmark or combining agents, memory, and planning does not establish human-level general intelligence. Results must include limitations and reproducible test conditions.

### Stage 7 status

Stage 7A/7B added fail-closed task validation. Stage 7C shortened the prompt, lowered the default output budget to 128 tokens, reduced context to 768 tokens, assigned requirement IDs deterministically, normalized cosmetic Markdown wrappers, and captured bounded response excerpts on parse failures. The offline suite passes (48 tests). Three compact-protocol live attempts still produced incomplete or malformed output on qwen2.5:0.5b; no live quality improvement is claimed. See docs/STAGE7_RESULTS.md.


## Local HTTP API (Stage 8)

Start the loopback-only API and dashboard in the foreground:

    PYTHONPATH=src python3 -m hyperspace_lab.api_cli --host 127.0.0.1 --port 8766

Available endpoints include `GET /health`, `GET /api/status`, read-only memory list/search/detail endpoints, redacted evaluation history, and `POST /api/plans` for validated proposals. Planner memory context is opt-in through explicit memory IDs. The API rejects public bind addresses and does not execute plans. See [the API contract and safety limits](docs/API.md).


The loopback-only local API also provides redacted, read-only evaluation history endpoints. They omit goals, prompts, plans, model excerpts, and raw report contents. See docs/API.md.

Stage 8C hardens the local API with structured JSON errors, strict request validation, explicit HTTP method handling, and no cross-origin CORS access.


## Dashboard roadmap

The dashboard feature set is being developed in stages. The current local release includes the overview, proposal-only planner, evaluation history and comparisons, browser-local human review history, memory editing/version restore, explainable lexical memory search, persistent research-goal/experiment tracking, evidence links from selected local evaluation cases, approval-gated suggestions grounded in explicitly selected saved memories, and local progress reports combining linked evidence with browser-local human feedback. The local dashboard and API remain loopback-only. Any hosted frontend must keep private memory and local inference endpoints off the public internet.

## Public website and deployment boundary

The `site/` directory is a separate, static public landing page deployed at https://hyperspace-agi-lab.vercel.app/. It contains project information and links to public documentation only. It does **not** host or proxy the interactive local dashboard, private API, Ollama inference, SQLite memory, or evaluation report contents. The interactive dashboard remains available only on the local Kali machine at `http://127.0.0.1:8766/`.


### Stage 13B — Explainable research priorities

The local dashboard now presents deterministic advisory priorities through `GET /api/research/priorities`. Each recommendation shows its goal/experiment/evidence references, reasons, score components, and a 0–100 heuristic priority score. The engine can surface baseline gaps, missing evidence/outcomes, unavailable reports, and recurring diagnostic flags. Scores are rule weights, not probabilities or expected success. Recommendations are read-only and require human review; no experiment is registered or executed automatically. See [`docs/STAGE13_RESULTS.md`](docs/STAGE13_RESULTS.md).

### Stage 13A — Research history insights

The local dashboard API now exposes a read-only descriptive history endpoint at `GET /api/research/insights`. It aggregates goal/experiment coverage, status counts, recurring diagnostic flags, and repeated lexical terms in manually entered outcomes. These are descriptive signals only, not semantic judgments, causal findings, or measures of model intelligence. See [`docs/STAGE13_RESULTS.md`](docs/STAGE13_RESULTS.md).

## Stage 14A — Human-gated research orchestration

The local dashboard assembles deterministic research-cycle drafts from recorded goals and explainable priorities. Stage 14B adds editable review, immutable approval/rejection history, and explicit one-time registration of approved proposals as `planned` experiments. Nothing executes automatically; evaluation runs remain separate manual actions. See `docs/STAGE14_RESULTS.md`.
