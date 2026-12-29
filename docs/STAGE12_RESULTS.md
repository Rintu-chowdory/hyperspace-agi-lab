# Stage 12A — Persistent research goals and experiment tracking

**Status:** Implemented; automated regression tests and static checks passed.

## Delivered

- Added `research_goals` and `research_experiments` tables to the existing private SQLite database. Experiments reference a goal through a foreign key; schema creation is safe and idempotent.
- Added a `ResearchStore` for bounded goal creation/listing, experiment registration/listing, and explicit status/outcome updates.
- Added loopback API endpoints for listing and creating goals/experiments and updating statuses. Updates use `expected_updated_at` optimistic concurrency tokens and reject stale writes with HTTP 409.
- Added a dashboard section to create goals, register experiment hypotheses and methods, and record status, outcome, and notes.
- Goal statuses are `active`, `paused`, `completed`, and `archived`. Experiment statuses are `planned`, `running`, `completed`, and `cancelled`.

## Human-control and privacy boundaries

- Stage 12A is record-keeping only. Registering an experiment does not run it, invoke Ollama, call a planner, select memories, or access external services.
- No experiment result is inferred from a status label; outcome and notes are explicitly entered by the user.
- Goal and experiment data share the existing private SQLite database outside Git. No private database, goals, experiment notes, or evaluation output is committed.
- The API/dashboard remain loopback-only. No public API, tunnel, reverse proxy, LAN binding, or Vercel integration was added.
- No Ollama service/configuration, n8n workflow, KI telephone assistant, or Kali Monitor Agent was changed.

## Validation

- Full regression suite: 89/89 tests passed.
- New tests cover persistence across store reopen, goal/experiment relationship, status transitions, explicit outcomes, validation, API create/list/update flow, missing parent goals, unknown fields, and stale-update conflicts.
- `node --check web/assets/app.js`, Python compilation, and `git diff --check` passed.
- No model inference was run.

## Limitations and next stages

- Goal and experiment records are manually maintained. Stage 12A does not automatically associate evaluation reports with experiments or derive outcomes.
- Browser interaction testing and a live API restart/smoke test remain to be completed before release.
- Stage 12B is planned to add evidence-linked summaries; Stage 12C may propose memory-informed experiments with explicit human approval; Stage 12D may add feedback analysis and progress reports. None of these follow-up capabilities are claimed as implemented here.
