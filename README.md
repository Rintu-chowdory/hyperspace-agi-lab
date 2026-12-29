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

## Initial architecture

1. **Inference adapter** — a narrow interface to a local Ollama endpoint.
2. **Memory** — local SQLite storage with explicit add, search, inspect, and delete operations.
3. **Planner** — converts a user goal into a proposed, reviewable sequence of steps.
4. **Research runner** — runs bounded experiments and records evaluation results.
5. **Safety layer** — denies privileged or destructive operations and requires user approval before any side effect.

See docs/ARCHITECTURE.md, docs/ROADMAP.md, and docs/LOCAL_SETUP.md.

## Current status

**Stage 1 complete; Stage 2 implemented and unit-tested.** The Ollama adapter and minimal CLI are implemented. The live inference smoke test is still pending. The memory system, planner, and experiment runner have not yet been implemented.

## Run the offline tests

    PYTHONPATH=src python3 -m unittest discover -s tests -v

## Run one bounded local prompt

    OLLAMA_HOST=http://172.17.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab --prompt "Explain what a hypothesis is in machine learning." --model qwen2.5:0.5b --max-tokens 96

See docs/LOCAL_SETUP.md for endpoint restrictions and resource limits.

## Upstream research

This project studies ideas and published materials from HyperspaceAI/agi (https://github.com/hyperspaceai/agi). That upstream repository is separate and remains the work of its respective contributors. No upstream source code is copied into this repository.

## Development environment

The initial target is a Linux computer with Python 3 and a locally running Ollama service. The first implementation avoids GPU-only dependencies and cloud API requirements.

## Responsible research

This project is an educational experiment. Passing a benchmark or combining agents, memory, and planning does not establish human-level general intelligence. Results must include limitations and reproducible test conditions.
