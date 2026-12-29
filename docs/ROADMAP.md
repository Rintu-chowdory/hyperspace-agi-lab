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
- [x] Run a live inference smoke test.

## Stage 3 — Explicit local memory
- [x] Implement SQLite schema and migration-free initial store.
- [x] Add save, search, inspect, list, export, and delete operations.
- [x] Add tests for persistence, isolation, validation, and deletion.
- [x] Keep the database outside the Git repository by default.
- [x] Integrate explicit, user-approved memory retrieval into inference prompts.

## Stage 4 — Reviewable planning
- [x] Define a typed plan format.
- [x] Validate plans before presenting them.
- [x] Keep plans proposal-only; no side effects are implemented.
- [x] Do not implement arbitrary shell or code execution.

## Stage 5 — Research and evaluation
- [x] Add small, repeatable planning cases and a human scoring rubric.
- [x] Track plan validity, latency, process resource metadata, and failure cases with a sequential local evaluation runner.
- [x] Record model/configuration metadata; human-reviewed comparisons remain pending and make no AGI claims.

## Out of scope for initial versions
- Distributed/P2P agent participation.
- Residential proxy, relay, or bandwidth sharing.
- Autonomous shell access or self-modifying code.
- Cloud API keys, paid services, wallets, staking, or token incentives.


## Stage 4 — Read-only planning (implemented)

- [x] Generate a goal-focused plan with the local Ollama model; live smoke-tested with qwen2.5:0.5b.
- [x] Validate JSON structure, task count, and bounded fields.
- [x] Allow only explicitly selected memory IDs.
- [x] Keep planning proposal-only: no command execution, file writes, or external actions.
- [x] Define a small documented evaluation set and human scoring protocol (`experiments/planner_cases.json`, `docs/PLANNER_EVALUATION.md`).
- [x] Implement opt-in sequential evaluation CLI, local report output, and offline tests.
- [x] Run all three evaluation cases sequentially on the local model.
- [ ] Obtain human rubric scores for all three plans; structural validity is not a quality score.


## Stage 6 — Constraint-aware planner quality (implemented, automated checks)
- [x] Pass case-specific requirements explicitly into the local planner prompt.
- [x] Bound requirement count and length before inference.
- [x] Record exact-phrase presence checks separately from structural validity.
- [x] Label phrase checks as heuristic evidence, not semantic validation or human scoring.
- [x] Add regression tests for requirement propagation and missing-phrase reporting.
- [x] Run a live dashboard smoke test and record the result and limitations (`docs/STAGE6_RESULTS.md`).
- [ ] Complete all three live cases; the full run did not complete on this CPU-only machine.
- [ ] Improve small-model output quality and obtain human rubric scores.

## Stage 7 — Planner quality diagnostics (closed; quality inconclusive)
- [x] Make the compact planner prompt request actionable descriptions and checkable success criteria.
- [x] Add deterministic diagnostics for fallback/truncated output, possibly vague success criteria, and missing requirement phrases.
- [x] Keep heuristic diagnostics separate from semantic quality scoring and human review.
- [x] Record the initial Stage 7 live smoke test and its limitations (docs/STAGE7_RESULTS.md).
- [x] Require 2–4 distinct, consecutively numbered task blocks with descriptions and observable success criteria.
- [x] Add requirement IDs and validate unknown, missing, duplicate, and repeated mappings.
- [x] Reject incomplete task blocks and duplicate task titles rather than silently supplying defaults.
- [x] Add regression tests for strict parsing and evaluation diagnostics.
- [x] Attempt a live smoke test using the Stage 7A/7B protocol and record the 120-second timeout (docs/STAGE7_RESULTS.md).
- [ ] Review the generated plan manually and compare it with the Stage 6 baseline.
- [x] Record Stage 7C compact-prompt benchmarks and malformed-output diagnostics.
- [x] Reduce planner context and default token budget for CPU-only inference.
- [x] Add deterministic requirement assignment and Markdown-wrapper normalization without relaxing task validation.
- [x] Attempt one bounded benchmark of the already-installed alternative model; record the timeout/resource limitation in `docs/STAGE7_RESULTS.md`.
- [ ] Obtain human rubric scores before claiming any quality improvement.


### Stage 7D closure note

The one permitted `llama3.2:latest` benchmark attempt failed at the 120-second limit without returning a plan. The API was reachable afterward, but the cause of the generation timeout is not proven. No further model benchmark is recommended on the current low-headroom machine. Stage 7D is closed as an inconclusive, documented attempt; human rubric scoring and manual plan-quality comparison remain open Stage 7 items.


## Stage 8 — Local Python API (implemented; loopback-only development service)
- [x] Add a dependency-free HTTP server and CLI entry point.
- [x] Bind only to loopback addresses and reject public/LAN binds.
- [x] Add health and project status endpoints.
- [x] Add bounded read-only memory list, search, and detail endpoints.
- [x] Add a validated planner proposal endpoint with explicit memory selection.
- [x] Reject unknown fields, oversized bodies, invalid inputs, and unsupported content types.
- [x] Keep plans proposal-only and map inference failures to controlled API responses.
- [x] Add API contract and safety documentation.
- [x] Add offline HTTP endpoint tests.
- [x] Run a live local API smoke test for health, status, and read-only memory access; record results.
- [x] Review evaluation report privacy and add redacted, read-only evaluation history endpoints.
- [x] Validate report IDs, pagination, report size, and reject symlink report files.
- [x] Add offline tests for redaction, traversal rejection, pagination, and symlink handling.
- [x] Standardise JSON error envelopes and HTTP error handling.
- [x] Reject unsupported HTTP methods with 405 and an Allow header.
- [x] Tighten memory query allow-list, duplicate parameter, and pagination validation.
- [x] Reject duplicate JSON keys and non-finite planner timeout values.
- [x] Confirm no cross-origin CORS access is enabled; document same-origin browser policy.
- [x] Add regression tests for API errors, methods, query validation, and request edge cases.
- [x] Review API error handling and same-origin browser policy before dashboard development.


## Stage 9 — Local research dashboard

**Initial implementation:** same-origin static dashboard served by the loopback-only Python API. Includes health/status overview, proposal-only planner form, explicit memory selection, read-only memory browser/search, and redacted evaluation history with diagnostic metrics. No automatic inference, plan execution, CORS, analytics, or third-party assets.

**Follow-up:** automated browser interaction/accessibility testing, richer statistical comparisons, and optional export/import of human review annotations. The initial comparison chart and browser-local scoring UI are implemented; annotations are not yet portable across devices. Deployment is deferred to Stage 10 and must not expose private local inference or memory endpoints.

## Stage 10 — Deployment and infrastructure

**Security boundary:** the public Vercel site is a static project landing page from `site/`. It does not connect to the private dashboard API, local Ollama, SQLite memory, or evaluation reports. The full interactive dashboard remains local on Kali at `127.0.0.1:8766`.

**Initial deployment:** public static site deployed at https://hyperspace-agi-lab.vercel.app/ from the GitHub `main` branch with `site/` as its root directory. Live checks confirm the site and stylesheet return HTTP 200 while public API paths return 404. No tunnel, reverse proxy, public API, or LAN binding is introduced. Follow-up: add automated static-site security checks and monitor Git-triggered deployments. Deployment status and URLs are recorded only after the platform confirms them.


## Stage 11 — Advanced memory and evaluation intelligence (implemented)

### Stage 11A — Memory version history (implemented)
- [x] Add an append-only prior-state table to the existing SQLite database with safe automatic schema creation.
- [x] Preserve content, tags, and timestamps before each actual edit; avoid creating revisions for no-op updates.
- [x] Add optimistic concurrency checks so stale editors cannot silently overwrite a newer memory.
- [x] Add bounded API history reads and validated local memory updates.
- [x] Add CLI edit/history commands and regression tests.
- [x] Add dashboard editing/history controls and an explicit restore workflow with optimistic concurrency.

### Remaining Stage 11 work
- [x] Add a portable, validated export/import format for browser-local human review annotations; preserve original evaluation reports.
- [x] Add bounded browser-local review score history and include it in portable review exports.
- [x] Add cross-run/model human-review comparisons with explicit sample counts and clear structural-vs-human-review distinctions.
- [x] Add explainable lexical memory retrieval diagnostics, relevance ranking, match-field/term coverage, and explicit non-injection metadata.


### Stage 11B — Dashboard editing and review portability (implemented)
- [x] Edit memory content and tags in the local dashboard.
- [x] Inspect bounded revision history and restore a selected prior snapshot.
- [x] Preserve the current memory version during restore and reject stale edits/restores.
- [x] Export/import browser-local review annotations using a versioned JSON format with strict validation and no overwrite of existing local reviews.
- [x] Keep evaluation reports immutable and review annotations in browser storage only.
- [ ] Complete interactive browser acceptance testing of memory restore and review import/export flows across separate browser profiles.


### Stage 11C — Review history and cross-run analytics (implemented)
- [x] Preserve a bounded timestamped review score history per report/case in browser-local storage.
- [x] Extend portable review export to version 2 while retaining version 1 import compatibility and no-overwrite safeguards.
- [x] Compare human scores per run and grouped by model with visible sample counts and interpretation caveats.
- [x] Keep subjective review annotations separate from structural/runtime evaluation metrics and private from the public site.
- [x] Run full tests, static checks, live API health check, and headless browser dashboard-load check; record limitations in `docs/STAGE11_RESULTS.md`.


### Stage 11D — Explainable memory retrieval diagnostics (implemented)
- [x] Preserve the existing substring search endpoint and add a separate ranked diagnostics endpoint.
- [x] Rank exact content phrases, content-token coverage, and tag-token coverage with visible score components.
- [x] Show matched fields, matched terms, and content/tag coverage in the local dashboard.
- [x] Add a CLI explain command for inspecting ranked matches without using the dashboard.
- [x] Explicitly mark search responses as non-injecting; planner memory context remains limited to manually selected memory IDs.
- [x] Add regression coverage for ranking, Unicode-aware casefolding, validation, API response shape, and no-injection behavior.


## Stage 12 — Adaptive Research Intelligence

### Stage 12A — Persistent goals and experiment tracking (implemented)
- [x] Add private SQLite tables for research goals and linked experiment records, using the existing local database.
- [x] Add bounded goal/experiment creation and listing APIs; validate all fields and foreign-key relationships.
- [x] Add explicit goal and experiment status updates with optimistic concurrency checks.
- [x] Add a local dashboard for creating goals, registering hypotheses/methods, and recording experiment outcomes/notes.
- [x] Keep tracking metadata-only: no model inference, automatic memory selection, experiment execution, or external actions.
- [x] Add persistence, validation, API flow, and stale-update regression tests.

### Stage 12B — Evidence-linked research summaries (implemented)
- [x] Link a research experiment to an existing local evaluation report and explicitly selected case IDs.
- [x] Validate report existence, case IDs, duplicate links, bounded notes, and experiment ownership.
- [x] Compute read-only summaries from redacted report case data: valid/failed counts, exact-phrase check counts, report-embedded human review counts, timing, and quality flags.
- [x] Display linked evidence and its caveats in the local research dashboard.
- [x] Keep evaluation reports immutable and distinguish report-embedded reviews from browser-local annotations.
- [x] Add persistence, validation, duplicate-link, report/case reference, API aggregation, and regression tests.

### Stage 12 follow-up stages (implemented)
- [x] Stage 12C — Memory-informed experiment suggestions with visible evidence and user approval; no automatic execution.
- [x] Stage 12D — Human feedback analysis and progress reporting with sample counts and clear heuristic limitations.


## Stage 13 — Research Intelligence & Adaptive Learning

### Stage 13A — Descriptive historical pattern analysis (implemented)
- [x] Add a deterministic, read-only analysis module for explicitly recorded research history.
- [x] Aggregate goal and experiment counts, status distribution, evidence availability, and record-coverage gaps with visible sample counts.
- [x] Surface recurring diagnostic flags across available linked evaluation evidence.
- [x] Surface repeated lexical terms in manually entered experiment outcomes, clearly labeled as lexical co-occurrences rather than semantic findings.
- [x] Add a bounded local API endpoint with strict no-query contract and regression coverage.
- [x] Document interpretation limits: user-entered metadata is unverified; runtime flags are not reasoning quality; no causal conclusions.

### Stage 13 follow-up (implemented)
- [x] Stage 13B — Explainable, advisory research-priority recommendations with evidence traceability and explicit human approval.
- [x] Stage 13C — Historical comparison of repeated weaknesses across comparable cases/runs, with sample-size and comparability warnings.


## Stage 14 — Human-Gated Research Orchestration

### Stage 14A — Deterministic research-cycle proposals (implemented)
- [x] Combine recorded goals, experiments, linked evidence diagnostics, and explainable priorities into bounded research-cycle drafts.
- [x] Produce a hypothesis draft, research question, experiment-design steps, procedural evaluation criteria, evidence references, and a next-decision prompt.
- [x] Add a read-only loopback API endpoint with a strict no-query contract.
- [x] Add a dashboard panel that displays sample counts, draft cycles, workflow steps, and safety state.
- [x] Require explicit human review; no cycle draft is persisted, registered, approved, or executed.
- [x] Add unit and API regression coverage for output shape, approval flags, and disabled actions.
- [x] Document that drafts are deterministic templates, not autonomous discoveries or evidence of AGI/ASI.

### Stage 14B — Explicit review, decision history, and planned registration (implemented)
- [x] Add persistent immutable approval/rejection records in the existing private SQLite database.
- [x] Allow the reviewer to edit title, hypothesis, method, and rationale before making a decision.
- [x] Require a saved `approved` decision before registering a proposal.
- [x] Register approved proposals exactly once as `planned` experiments; never execute them.
- [x] Reject registration of rejected proposals and duplicate registration attempts.
- [x] Display saved decisions and registration status in the research dashboard.
- [x] Add storage and API tests for approval, rejection, persistence, immutable decisions, and idempotency safeguards.


### Stage 14C — Final integration, security-boundary, and release review (implemented)
- [x] Reconcile the README, architecture, API contract, stage results, and roadmap with the actual implemented behavior.
- [x] Verify that the private API remains loopback-only, same-origin, bounded, and explicitly documented as unauthenticated/non-production.
- [x] Verify local database, generated evaluation reports, secrets, and model artifacts are excluded from Git.
- [x] Verify the public `site/` deployment remains separate from the private API, dashboard, Ollama, memory, and evaluation data.
- [x] Run the complete offline Python and JavaScript regression suites plus syntax/compile/diff checks.
- [x] Verify live local API health and headless dashboard rendering without invoking model inference or changing user research data.
- [x] Freeze feature development at v1.0; future changes are maintenance-only.

## Roadmap closure — v1.0

The planned feature roadmap is complete and frozen. Stage 7's live planner-quality work remains inconclusive, and manual human rubric scoring/interactive acceptance tasks noted in earlier stage reports remain research limitations rather than silently completed claims. The current release does not establish AGI/ASI or reliable semantic reasoning improvement. Future work is limited to bug fixes, security/dependency maintenance, documentation corrections, and narrowly scoped reliability improvements. No Stage 15 is planned.
