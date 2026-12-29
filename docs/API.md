# Local HTTP API

The API is a small standard-library HTTP server for local dashboard development. It binds to loopback only and does not add a cloud service or background daemon.

## Start

From the repository root:

    PYTHONPATH=src python3 -m hyperspace_lab.api_cli --host 127.0.0.1 --port 8766

Stop with Ctrl+C. The server is foreground-only and does not install or enable a system service.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Liveness response |
| GET | /api/status | Project/API status and safety mode |
| GET | /api/memories?limit=50&offset=0 | Read a bounded page of saved memories |
| GET | /api/memories?q=term&limit=50 | Search saved memory content and tags (substring, newest first) |
| GET | /api/memories/search?q=term&limit=50 | Ranked lexical search with explainable score components; never injects memory |
| GET | /api/memories/{id} | Read one saved memory |
| GET | /api/memories/{id}/history?limit=50 | Read prior versions of one memory |
| PUT | /api/memories/{id} | Update one memory and preserve its previous version |
| POST | /api/memories/{id}/restore | Restore one prior revision while preserving the current version |
| GET | /api/evaluations?limit=20&offset=0 | List sanitised evaluation summaries |
| GET | /api/evaluations/{report_id} | Read one sanitised evaluation summary |
| POST | /api/plans | Generate one validated, proposal-only plan |
| GET | /api/research/insights | Read-only descriptive research history |
| GET | /api/research/priorities | Read-only heuristic priority recommendations |
| GET | /api/research/improvement | Read-only comparable-run analysis |
| GET | /api/research/orchestration | Read-only deterministic research-cycle drafts and saved decisions |
| GET/POST/PUT | /api/research/goals | List/create goals and update goal status (PUT uses `/api/research/goals/{id}/status`) |
| GET/POST/PUT | /api/research/experiments | List/create experiments and update status (PUT uses `/api/research/experiments/{id}/status`) |
| GET/POST | /api/research/experiments/{id}/evidence | Read/link selected local evaluation evidence |
| POST | /api/research/suggestions | Draft suggestions from explicitly selected memories |
| POST | /api/research/cycle-decisions | Save one immutable approval/rejection decision |
| POST | /api/research/cycle-decisions/{decision_id}/register | Register an approved proposal once as a planned experiment |

Example health check:

    curl http://127.0.0.1:8766/health

Example memory list:

    curl 'http://127.0.0.1:8766/api/memories?limit=20'

Example plan request:

    curl -X POST http://127.0.0.1:8766/api/plans \
      -H 'Content-Type: application/json' \
      -d '{"goal":"Build a local research dashboard","model":"qwen2.5:0.5b","max_tokens":96,"timeout":45}'

Optional plan fields are memory_ids and requirements. Memory is included only when valid IDs are explicitly supplied. No memory is automatically injected.

## Safety and limits

- Only 127.0.0.1, localhost, or ::1 bind addresses are accepted. Public/LAN bind addresses are rejected.
- The API has no authentication layer because it is intended for loopback-only development. Do not expose it through a reverse proxy, tunnel, port-forward, or public deployment.
- Request bodies are limited to 16 KiB and must be JSON objects with Content-Type: application/json.
- Unknown request fields are rejected.
- Planner goal, model name, token count, timeout, memory IDs, and requirement count/length are bounded.
- Memory listing and history endpoints are read-only. PUT updates only the selected memory; every changed prior state is preserved in the local SQLite revision table. There is no HTTP create, export, or delete endpoint.
- Plan generation calls the existing local Ollama adapter; there is no cloud fallback.
- Plans are validated proposals only. No shell, Python, SQL, file, browser, or external action execution is available.
- Responses use Cache-Control: no-store and X-Content-Type-Options: nosniff; request bodies and memory contents are not written to server logs.
- Error responses use a stable JSON envelope with error.code and error.message; planner errors also include execution_performed: false.
- GET, POST, and PUT are supported on their documented routes. Other methods return HTTP 405 with an Allow header.
- Query parameters are allow-listed, duplicate parameters are rejected, and pagination is bounded.
- JSON request objects reject duplicate keys and non-finite numeric values. Planner timeouts must be finite and within the documented range.
- No CORS allow-origin headers are emitted. Browser access is same-origin only; cross-origin requests are intentionally not enabled.
- The server is a development API, not a production-hardened multi-user service. It has no TLS, authentication, rate limiting, or cross-origin browser policy.

## Evaluation history (Stage 8B)

- GET /api/evaluations lists timestamped reports from the project's fixed experiments/results directory. limit is 1..100 and offset is 0..10000.
- GET /api/evaluations/{report_id} accepts only IDs matching evaluation_YYYYMMDDTHHMMSSZ.
- Both endpoints are read-only and never run model inference.
- Responses are deliberately redacted: they include report timestamp, model name, aggregate case counts, case IDs/status, elapsed time, requirement-check status, quality flags, and human-scoring status.
- They do not return goals, prompts, plan text, model-response excerpts, errors, memory content, or raw report JSON.
- Only regular non-symlink JSON files with the expected generated filename pattern are considered. Files are limited to 2 MiB. Malformed/unreadable reports are skipped or return not found.
- The report directory is fixed by the application; clients cannot supply filesystem paths.

Example list:

    curl 'http://127.0.0.1:8766/api/evaluations?limit=20&offset=0'

Example detail (replace the ID with one returned by the list):

    curl http://127.0.0.1:8766/api/evaluations/evaluation_20261229T201717Z

This remains a local development API. Redaction reduces accidental disclosure but is not a substitute for authentication; do not expose the service outside loopback.


## Stage 8C hardening

Stage 8C adds consistent JSON errors, explicit method rejection, stricter memory query validation, duplicate JSON-key rejection, non-finite timeout rejection, and same-origin-only browser policy (no CORS headers). Automated regression coverage includes these behaviours.

## Stage 8 initial smoke test

On 2026-12-29, the API was started locally on port 18765 and the following requests returned HTTP 200: `/health`, `/api/status`, and `/api/memories?limit=2`. The memory endpoint returned the existing local entry without modifying it. The server was then stopped. Planner inference was not triggered by this smoke test, avoiding another model load after the Stage 7D resource-constrained attempt; the planner endpoint is covered by offline tests with a fake planner.


## Local dashboard (Stage 9)

Open `http://127.0.0.1:8766/` after starting the API. The static dashboard is served by this same Python process; no separate frontend server, CORS exception, remote CDN, analytics, or cloud dependency is used. It consumes the existing health, status, memory, evaluation, and planner endpoints. Static files are limited to the project `web/` directory, regular files only, and a 1 MiB per-file limit.


## Memory versioning (Stage 11A)

- Every successful content/tag change snapshots the previous content, tags, and timestamp in `memory_revisions` in the same SQLite transaction.
- No-op updates do not create revisions. Deleting a memory through the local CLI removes its revisions through the SQLite foreign-key cascade.
- `expected_updated_at` is an optimistic concurrency token. If the memory changed since it was read, the update returns HTTP 409 instead of overwriting newer content.
- Timestamps now include microseconds so rapid successive edits have distinct concurrency tokens.
- `GET /api/memories/{id}/history` returns previous snapshots only, newest first; the current version remains available from `GET /api/memories/{id}`.
- CLI commands: `python3 -m hyperspace_lab.memory_cli edit ID "new text" --tags tag1,tag2` and `python3 -m hyperspace_lab.memory_cli history ID`.
- This is still a loopback-only local API. Do not expose it through Vercel, a tunnel, reverse proxy, port forwarding, or LAN binding.

Example update (use the current `updated_at` value from the memory GET response):

    curl -X PUT http://127.0.0.1:8766/api/memories/1 \
      -H 'Content-Type: application/json' \
      -d '{"content":"Revised local research note","tags":["research"],"expected_updated_at":"TIMESTAMP_FROM_GET"}'

## Memory restore (Stage 11B)

`POST /api/memories/{id}/restore` accepts exactly `revision_id` and `expected_updated_at`. The selected revision must belong to that memory. The current state is appended to revision history before the selected snapshot becomes current. A stale concurrency token returns HTTP 409. Restores are reversible because the displaced current state is retained as a new revision.


## Explainable memory search (Stage 11D)

Example:

    curl 'http://127.0.0.1:8766/api/memories/search?q=local-first&limit=20'

The response contains the memory entry, relevance_score, score_components, matched_fields, matched_terms, query_terms, content_coverage, and tag_coverage. Ranking version is lexical_heuristic_v1. Scoring adds 100 points for an exact case-folded query phrase in content, up to 50 points for content-token coverage, and up to 30 points for tag-token coverage. Ties are ordered by descending memory ID. These heuristic points are not probabilities or semantic similarity. The response includes memory_injection=false; this endpoint is read-only and does not change planner behavior. Planner context remains restricted to memory IDs explicitly selected by the user.


## Research tracking (Stage 12A)

Research goals and experiment metadata are stored in the same private SQLite database as local memories. The endpoints are available only through the existing loopback-only API.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | /api/research/insights | Read-only descriptive aggregates across the latest 100 goals and experiments, including recurring diagnostic flags and outcome terms |
| GET | /api/research/goals?limit=&offset= | List research goals |
| POST | /api/research/goals | Create a goal with title and optional description |
| PUT | /api/research/goals/{id}/status | Update a goal status with an optimistic concurrency token |
| GET | /api/research/experiments?goal_id=&limit=&offset= | List experiments, optionally filtered by goal |
| POST | /api/research/experiments | Register an experiment linked to an existing goal |
| POST | /api/research/suggestions | Propose up to five experiment ideas using an explicitly selected goal and memory IDs; read-only |
| PUT | /api/research/experiments/{id}/status | Update status, outcome, and notes with an optimistic concurrency token |

Goal statuses: `active`, `paused`, `completed`, `archived`. Experiment statuses: `planned`, `running`, `completed`, `cancelled`. Titles, descriptions, hypotheses, methods, and notes have explicit length bounds. Unknown JSON fields and duplicate query parameters are rejected. Stale updates return HTTP 409.

Example goal:

    curl -X POST http://127.0.0.1:8766/api/research/goals \
      -H 'Content-Type: application/json' \
      -d '{"title":"Improve planner reliability","description":"Track repeatable local tests."}'

Example experiment:

    curl -X POST http://127.0.0.1:8766/api/research/experiments \
      -H 'Content-Type: application/json' \
      -d '{"goal_id":1,"title":"Baseline fixture run","hypothesis":"The fixture suite detects parser regressions.","method":"Run the offline test suite."}'

Creating or updating these records does not execute experiments, call a model, select or inject memories, access external services, or modify evaluation reports. This API remains unauthenticated and must not be exposed outside loopback.


### Evidence links (Stage 12B)

| Method | Route | Purpose |
| --- | --- | --- |
| POST | /api/research/experiments/{id}/evidence | Link one existing local evaluation report and selected case IDs to an experiment |
| GET | /api/research/experiments/{id}/evidence | List evidence links and calculate current redacted case aggregates |

POST body example:

    {
      "report_id": "evaluation_20261229T190046Z",
      "case_ids": ["dashboard-local", "python-tests"],
      "note": "These cases test the parser and local dashboard requirements."
    }

A report must already exist in the configured local results directory. Case IDs must be present in that report. A report can be linked only once to a given experiment; a second link returns HTTP 409. Evidence links are stored in SQLite. GET summaries are computed from the current redacted report when requested and include selected-case counts, valid/failed outcomes, exact-phrase check counts, report-embedded human-scored counts, mean wall duration, and distinct quality flags. Missing/deleted reports are identified as unavailable rather than silently discarded.

These are descriptive report aggregates, not semantic assessments. Exact-phrase checks are not semantic validation. Human scores saved in browser-local storage are not included; only scores embedded in the evaluation report are counted. The underlying evaluation report is never changed by linking evidence.


## Memory-informed experiment suggestions (Stage 12C)

`POST /api/research/suggestions` accepts exactly `goal_id` and `memory_ids`. The goal must exist; callers must explicitly select 1–10 existing memory IDs, without duplicates. The endpoint returns up to five draft suggestions, each with a hypothesis, bounded method, selected-memory excerpt, rationale, potential gap, matched lexical terms, and a transparent lexical-overlap score. It uses no model inference and does not persist a suggestion or modify memories, goals, experiments, or evidence.

Example (replace IDs with values returned by the local API):

    curl -X POST http://127.0.0.1:8766/api/research/suggestions \
      -H 'Content-Type: application/json' \
      -d '{"goal_id":1,"memory_ids":[1]}'

The dashboard separately asks for confirmation before registering a suggestion. Registration creates a `planned` experiment record only; it does not run it. The ranking is lexical overlap, not semantic similarity, probability, or proof that a saved observation is true. Saved memory text is treated as reference data, not instructions. The API remains loopback-only.


## Research progress reports (Stage 12D)

Stage 12D adds no API endpoint and no server-side storage. The dashboard builds the report in the browser from the existing goal, experiment, evidence, evaluation-summary, and browser-local review data. Human reviews are matched to evidence using exact report and case IDs. The Markdown export is created locally in the browser. Review scores and notes are not transmitted to the API. Repeated note terms are lexical counts only, not sentiment or semantic analysis.


### Research history insights (Stage 13A)

`GET /api/research/insights` accepts no query parameters. It aggregates up to the latest 100 goals and 100 experiments, reports status and coverage counts, and summarizes repeated diagnostic flags across available linked evaluation reports. It also lists repeated lexical terms in manually entered outcomes. The response includes sample sizes and explicit interpretation limits. Missing report files are counted as unavailable evidence links. This endpoint is deterministic and read-only: it does not call a model, create recommendations, change research records, or execute experiments. Repeated terms are not sentiment or semantic analysis; flags are not reasoning-quality measures.


### Explainable research priorities (Stage 13B)

`GET /api/research/priorities` accepts no query parameters. It returns up to 30 deterministic advisory items derived from the latest 100 goals and experiments and their linked local evaluation evidence. Rules currently surface active goals without experiments, completed experiments without evidence, completed experiments without recorded outcomes, unavailable evidence links, and diagnostic flags repeated across at least two available evidence links.

Each recommendation includes a stable ID, kind, bounded 0–100 priority points, priority label, suggested next step, goal and experiment references, evidence references, score components, reasons, and explicit `approval_required=true` / `automatic_action=false` fields. The response includes the scoring rule weights and interpretation limits. Priority points are heuristic rule weights, not probability, confidence, utility, or expected success. Missing evidence is a traceability gap, not a negative result. Repeated diagnostic flags are not semantic reasoning assessments or causal explanations. Browser-local human reviews are not included because they are not transmitted to the API.

The endpoint is read-only. It does not create experiments, update statuses, select memories, call a model, or execute any action. Users must review recommendations and separately use the existing dashboard controls to make changes. The API remains loopback-only.


## Stage 13C — adaptive improvement tracking

`GET /api/research/improvement` reads up to the latest 100 local evaluation reports and compares adjacent reports only when evaluation type, model name, token limit, and timeout are identical. Within a compatible pair, exact matching case IDs must also have the same private case-definition fingerprint and identical explicit memory-ID context. The response counts same-ID cases excluded because their definition or memory context changed. The response exposes previous/current report IDs, configuration, matched and unmatched sample counts, structural status transitions, exact-phrase check transitions, report-embedded human-score transitions when both values exist, diagnostic flag changes, and duration deltas.

No inference or experiment execution occurs. Browser-local human review annotations are not included. Different model/configuration runs are not compared. Structural status and exact-phrase changes are not semantic reasoning measures; human scores are subjective; diagnostic changes do not establish causality or prove a problem was fixed. The endpoint accepts no query parameters and remains loopback-only.


## Human-gated research orchestration (Stage 14A)

`GET /api/research/orchestration` accepts no query parameters. It combines the latest 100 recorded goals and experiments with the existing explainable priority rules and returns up to 20 draft research cycles. Each draft includes its triggering gap, a bounded hypothesis draft, research question, proposed experiment design, procedural evaluation criteria, related experiment IDs, evidence references, and a suggested next decision.

The orchestration output is deterministic and template-based; it is not model-generated discovery. It is read-only and does not persist drafts, register experiments, update records, select memories, call Ollama, or execute evaluations. `approval_required=true`, `automatic_action=false`, and `execution_ready=false` are explicit on each cycle. A human must review and separately register any experiment; running an evaluation remains a separate manual action. Priority scores remain heuristic points, not probability or expected success. Structural evaluation checks are not semantic reasoning-quality measures. The API remains loopback-only.

## Research-cycle approval and registration (Stage 14B)

`POST /api/research/cycle-decisions` stores an immutable human decision for one proposal. Required JSON fields: `proposal_id`, `goal_id`, `title`, `hypothesis`, `method`, and `decision` (`approved` or `rejected`); optional `rationale` is limited to 1,000 characters. The title, hypothesis, method, and rationale are validated and saved as the reviewed snapshot. A proposal can receive only one decision; duplicate decisions return HTTP 409. Decisions are retained in the private SQLite database and included as `decisions` in the orchestration response.

`POST /api/research/cycle-decisions/{decision_id}/register` accepts an empty JSON object. It creates a `planned` research experiment only if the saved decision is `approved`. Rejected or missing decisions cannot be registered. A decision can be registered only once; repeated registration returns HTTP 409. The response explicitly includes `executed: false`. Registration never calls a model or runs an evaluation. Evaluation execution remains a separate manual CLI action. The API remains loopback-only.


## Release boundary (v1.0)

The Stage 14C release review closes the planned feature roadmap. The API remains a single-user local development interface, not a production service. Keep it on loopback. The static public website is not a deployment target for this API or dashboard. Future maintenance should preserve these boundaries and avoid treating heuristic outputs as semantic capability measures.
