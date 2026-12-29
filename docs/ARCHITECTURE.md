# Architecture

## Design goal

Build a small, inspectable local research environment from independently testable components. Components communicate through narrow interfaces and pass structured data rather than executing arbitrary model-generated code.

## Components

### 1. Local model adapter
- Connect only to a configured local Ollama endpoint.
- Expose a minimal generate interface.
- Use explicit model names and bounded token/time limits.
- Do not silently fall back to cloud providers.

### 2. Memory store
- SQLite database stored outside the Git repository by default.
- Store only user-approved notes and experiment records explicitly passed to the memory API or CLI.
- Provide save, search, inspect, list, export, and delete operations.
- Create owner-only database files where POSIX permissions are supported.
- Refuse symbolic links as database paths.
- Never store credentials, access tokens, or secrets.

### 3. Planner
- Turn a goal into a proposed list of typed steps.
- Distinguish information gathering from actions with side effects.
- Require explicit human approval for all side-effecting steps.
- Never evaluate model output as shell, Python, SQL, or JavaScript code.

### 4. Experiment runner
- Execute only allow-listed, bounded experiment functions.
- Enforce limits for runtime, memory, input size, and output size.
- Record configuration, model identifier, metrics, and errors.
- Keep datasets and generated artifacts out of Git unless deliberately curated.

### 5. Safety boundary
- Network access disabled by default except the explicitly configured local Ollama endpoint.
- No P2P participation, proxying, relaying, staking, wallets, or compute sharing.
- No automatic startup services or background daemons.
- No access to unrelated projects, workflows, credentials, or personal files.

## Data flow

User goal -> planner proposal -> human review -> approved bounded experiment -> local model adapter -> evaluation -> local result record.

Memory retrieval may provide context to the planner in a future, explicitly enabled feature, but memory content is currently standalone data and never executable instructions.


## Local HTTP API (Stage 8 foundation)

A standard-library HTTP server exposes a narrow loopback-only interface for dashboard development. It provides health/status, read-only memory list/search/detail, and validated planner proposal endpoints. It does not expose memory mutation, arbitrary file access, command execution, or public network binding. Planner requests can include memory only by explicit IDs. The API is a local development interface, not a production multi-user service; it has no authentication, TLS, or rate limiting. See `docs/API.md`.
