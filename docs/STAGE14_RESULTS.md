# Stage 14A Results — Human-Gated Research Orchestration

## Delivered

Stage 14A adds a deterministic research-cycle proposal layer on top of the Stage 13 research intelligence features.

- New module function: `build_research_orchestration(...)` in `src/hyperspace_lab/research_intelligence.py`.
- New endpoint: `GET /api/research/orchestration`.
- New local dashboard panel: **Research cycle proposals**.
- Each cycle draft includes the source priority/gap, linked goal, hypothesis draft, research question, bounded experiment-design steps, procedural evaluation criteria, related experiment IDs, evidence references, and a next-decision prompt.
- The response includes a transparent workflow and explicit safety-state fields.

## Safety and scope

The endpoint is read-only. It does not persist proposals, create or update goals/experiments/evidence, select memories, call Ollama, run an evaluation, or contact an external service. Each draft has `approval_required=true`, `automatic_action=false`, and `execution_ready=false`. The API remains loopback-only.

Drafts are deterministic templates selected from explainable priority categories. They are not model-generated discoveries, scientific findings, or evidence of AGI/ASI. Priority values remain heuristic points. Evaluation criteria are procedural safeguards; structural checks do not establish semantic reasoning quality. Human approval and experiment registration are separate from evaluation execution.

## Validation

- Full Python regression suite: **110 tests passed**.
- New unit test checks a baseline cycle draft and its no-action safety fields.
- New API test checks endpoint output, safety flags, and query-parameter rejection.
- JavaScript syntax check: passed (`node --check web/assets/app.js`).
- Python bytecode compilation: passed for the changed modules.
- `git diff --check`: passed.
- Live API health: HTTP 200; orchestration endpoint returned the expected schema and all no-action safety flags.
- Query-parameter rejection: HTTP 400 as specified.
- Dashboard asset served successfully; headless Chromium rendered the Stage 14A panel, loaded the live API response, and displayed the no-goals empty state plus human-controlled workflow.
- Existing local database currently has zero research goals and experiments, so the live dashboard correctly shows zero cycle drafts. Unit/API tests exercise a goal-backed cycle draft.

## Stage 14B — Explicit review and approval workflow

### Delivered

- Added persistent `research_cycle_decisions` storage to the existing private SQLite database.
- Dashboard reviewers can edit the proposal title, hypothesis, and method, add an optional rationale, then explicitly approve or reject.
- Decision snapshots are immutable and visible after refresh/restart. A proposal accepts one decision only.
- Only an approved decision can be registered, and registration creates one `planned` experiment linked to the original research goal.
- Duplicate registration is rejected. Rejected proposals cannot be registered.
- The registration API returns `executed: false`; it never runs the experiment or calls Ollama.
- New endpoints: `POST /api/research/cycle-decisions` and `POST /api/research/cycle-decisions/{decision_id}/register`.

### Safety

Approval is an explicit user action; the server does not infer approval from viewing or editing. Decision records are immutable in this workflow. Registration is a separate explicit action after approval and is one-time. The created experiment remains `planned`. Evaluation execution remains a separate manual CLI action. Existing generic research-goal and experiment-management endpoints remain available as before; the new approval gate governs proposals originating from the Stage 14 orchestration panel.

### Validation

- Full Python regression suite: **113 tests passed**.
- New storage tests cover persistence, immutable decisions, rejected-proposal blocking, approved registration, and duplicate-registration blocking.
- New API test covers explicit rejection, approval, planned-only registration, duplicate decision and registration rejection.
- JavaScript syntax, Python compilation, `git diff --check`, live API and dashboard rendering checks are run before commit.
