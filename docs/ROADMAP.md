# Roadmap

## Stage 0 — Foundation
- [x] Establish repository and research boundaries.
- [x] Document local-first architecture and safety requirements.
- [x] Exclude credentials, databases, models, and generated artifacts from Git.

## Stage 1 — Environment inspection
- [x] Detect Python version and available resources.
- [x] Check whether the local Ollama endpoint is reachable.
- [x] List local model identifiers without starting or changing services.
- [x] Record a baseline report without personal or secret data.

## Stage 2 — Minimal inference adapter
- [x] Implement a small Ollama client with timeouts and bounded outputs.
- [x] Add offline unit tests using mocked responses.
- [x] Refuse non-local endpoints and avoid cloud fallback.
- [ ] Run a live inference smoke test after reviewing resource impact.

## Stage 3 — Explicit local memory
- [ ] Implement SQLite schema and migration.
- [ ] Add create, search, inspect, export, and delete operations.
- [ ] Add tests for data isolation and deletion.

## Stage 4 — Reviewable planning
- [ ] Define a typed plan format.
- [ ] Validate plans before presenting them.
- [ ] Require human approval before side effects.
- [ ] Do not implement arbitrary shell or code execution.

## Stage 5 — Research and evaluation
- [ ] Add small, repeatable reasoning and planning tasks.
- [ ] Track accuracy, latency, resource use, and failure cases.
- [ ] Compare model configurations without claiming AGI.

## Out of scope for initial versions
- Distributed/P2P agent participation.
- Residential proxy, relay, or bandwidth sharing.
- Autonomous shell access or self-modifying code.
- Cloud API keys, paid services, wallets, staking, or token incentives.
