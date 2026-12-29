# Hyperspace AGI Lab

A local-first research and engineering environment for studying practical building blocks of general-purpose AI systems: local inference, explicit memory, constrained planning, repeatable evaluation, research tracking, and human-gated experiment proposals.

**This is an independent research project. It does not implement AGI or ASI and makes no claim to have achieved either.** It is not an official HyperspaceAI project.

## Release status

**v1.0 feature set complete — Stage 14C release review passed.** The feature roadmap is frozen. Future work is limited to bug fixes, dependency/security maintenance, documentation corrections, and narrowly scoped reliability improvements. No Stage 15 is planned.

The project is designed for local experimentation on modest hardware. Live planner quality remains limited and has not been shown to improve reliably on the available small CPU-only models. Structural validity, exact-phrase checks, lexical rankings, diagnostic flags, and heuristic priorities are not semantic reasoning scores or evidence of general intelligence.

## What is included

- **Local inference adapter:** bounded requests to an explicitly local Ollama endpoint, with no cloud fallback.
- **Persistent memory:** private SQLite storage, explicit save/search/edit/history/restore/export/delete operations, and optimistic concurrency. Memories are never automatically injected into prompts.
- **Read-only planner:** local model output is parsed and validated as a bounded proposal. Generated text is never evaluated as shell, Python, SQL, or JavaScript.
- **Evaluation runner:** opt-in sequential local inference cases with configuration, runtime/resource metadata, and transparent structural/phrase diagnostics. Reports may contain prompts and model output and remain local.
- **Loopback API and dashboard:** same-origin local UI for health, planning, memory, evaluation history, research goals/experiments, evidence links, human reviews, research insights, priorities, and orchestration.
- **Research intelligence:** deterministic historical summaries, explainable advisory priorities, comparable-run diagnostics, and template-based research-cycle proposals.
- **Human-gated workflow:** proposals can be edited, explicitly approved or rejected, and approved proposals can be registered once as `planned` experiments. Registration never executes an experiment.

## Safety and privacy boundaries

- The interactive API/dashboard binds only to `127.0.0.1`, `localhost`, or `::1`. It has no authentication, TLS, or rate limiting and is **not a production multi-user service**. Never expose it through a public tunnel, reverse proxy, port forwarding, or LAN binding.
- The Ollama adapter accepts only configured local/private endpoints and does not fall back to a hosted model provider.
- Memory context is included only through memory IDs explicitly selected for an individual request.
- Plans and research proposals do not execute commands, edit files, or take external actions.
- Registering an approved Stage 14 proposal creates a `planned` record only. Evaluation runs remain separate, manual CLI actions.
- SQLite memory/research data and evaluation reports stay outside the public site and are excluded from Git. SQLite files are not encrypted; do not store credentials or highly sensitive information.
- The public Vercel site is a separate static landing page from `site/`. It does not host or proxy the private dashboard, API, local inference, memory, or evaluation reports.
- No P2P participation, proxy/relay, wallet, staking, token incentive, or distributed compute service is implemented.

## Run locally

From the repository root on the Kali machine:

```bash
PYTHONPATH=src python3 -m hyperspace_lab.api_cli --host 127.0.0.1 --port 8766
```

Open <http://127.0.0.1:8766/> on that machine. Keep the process in the foreground and stop it with Ctrl+C. Do not expose this port outside loopback.

A bounded local prompt can be run separately:

```bash
OLLAMA_HOST=http://127.0.0.1:11434 PYTHONPATH=src python3 -m hyperspace_lab \
  --prompt "Explain what a hypothesis is in machine learning." \
  --model qwen2.5:0.5b --max-tokens 96
```

Use the Ollama endpoint appropriate to your local network/container setup. The example above assumes Ollama is reachable on loopback. The API itself does not change Ollama's service configuration.

## Run the offline tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
node tests/test_progress_report.js
node --check web/assets/app.js
```

The Python suite uses mocked/local fixtures and does not require a live model inference. Live inference is a separate, explicit action.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Local setup and memory](docs/LOCAL_SETUP.md)
- [API contract and security limits](docs/API.md)
- [Planner evaluation protocol](docs/PLANNER_EVALUATION.md)
- [Completed roadmap and remaining research limitations](docs/ROADMAP.md)
- [Stage 14 and final release review](docs/STAGE14_RESULTS.md)
- Stage-specific results: `docs/STAGE5_RESULTS.md` through `docs/STAGE14_RESULTS.md` (where applicable).

## Public project page

<https://hyperspace-agi-lab.vercel.app/> — static project information only. Source code: <https://github.com/Rintu-chowdory/hyperspace-agi-lab>.

## Responsible research

Combining memory, planning, evaluation, and agent-like workflows does not establish human-level general intelligence. Results must be interpreted within their sample sizes, model/configuration limits, and documented methodology. Human review remains essential, and unverified user-entered notes are not ground truth.
