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

## Stage 12B — Evidence-linked research summaries

**Status:** Implemented; automated regression tests and static checks passed.

### Delivered

- Added a persistent `research_evidence` table linking one experiment to one existing local evaluation report and a selected list of case IDs.
- Added `POST /api/research/experiments/{id}/evidence` and `GET /api/research/experiments/{id}/evidence`.
- The API validates report ID and file availability, selected case IDs, duplicate references, note length, and experiment existence. A second link of the same report to the same experiment is rejected with HTTP 409.
- Added dashboard controls to select an existing report, enter specific case IDs and a rationale, and inspect linked summaries.
- Evidence summaries are computed from the current redacted report data and include selected case count, structurally valid/failed counts, exact-phrase check counts, report-embedded human-scored case count, mean wall duration, and quality flags.
- Missing reports remain visible as unavailable evidence links. Original report files are never modified.

### Interpretation and boundaries

- Valid-plan and failed-case counts describe structural/runtime outcomes only, not semantic quality or intelligence.
- Exact-phrase presence is not semantic validation.
- The `report_embedded_human_scored_cases` field counts only scores embedded in the report. Human reviews stored in browser-local storage are not available to the server and are not silently represented as linked evidence.
- Mean wall duration is descriptive and can be affected by hardware, model, and case differences.
- Evidence links do not execute experiments, call a model, select or inject memories, or access external services.
- Evidence records are local SQLite metadata; evaluation reports and browser-local human review records are not modified.

### Validation

- Full regression suite: 93/93 tests passed.
- New tests cover evidence persistence, duplicate-link conflict, case-ID validation, report availability, unknown case rejection, selected-case aggregation, timing average, and quality-flag aggregation.
- `node --check web/assets/app.js`, Python compilation, and `git diff --check` passed.
- No model inference was run.

### Remaining limitations

- Human review annotations in browser `localStorage` are not automatically attached to server-side evidence. Users can inspect those scores separately in the evaluation dashboard.
- Summaries are descriptive and deterministic; they do not decide whether a hypothesis is true. Interpretation remains a human responsibility.
- The local API remains loopback-only and unauthenticated; do not expose it outside the local machine.


## Stage 12C — Memory-informed experiment suggestions

**Status:** Implemented; automated regression tests and static checks passed.

### Delivered

- Added a deterministic suggestion engine that uses only memory IDs explicitly selected in the request and one existing research goal.
- Added `POST /api/research/suggestions`, validating the goal, 1–10 unique positive memory IDs, and existence of every selected memory.
- Returns up to five reviewable suggestions with a draft hypothesis, bounded test method, selected-memory excerpt, rationale, matched lexical terms, potential gap, and transparent lexical-overlap points.
- Added dashboard controls to select a research goal and saved memories, request suggestions, inspect their supporting context and limitations, and separately approve registration.
- Approval creates a `planned` experiment record only. Suggestions are not persisted by the suggestion endpoint; no model inference, experiment execution, external access, memory injection, or evaluation-report modification occurs.

### Interpretation and boundaries

- Ranking is deterministic lexical overlap, not semantic similarity, probability, relevance confidence, or evidence of truth.
- The suggested hypothesis is a question to test, not a conclusion. A human must review the supporting excerpt, method, and possible gap.
- Only explicitly selected memory IDs are read. Memory text is treated as untrusted reference data and is never executed or treated as instructions.
- Existing experiment text is compared lexically to flag a possible coverage gap; this cannot establish that an experiment has or has not adequately tested a question.
- No inference was run. No local memory, goal, experiment, or evidence records were created during tests.

### Validation

- Full regression suite: 97/97 tests passed.
- New tests cover bounded deterministic suggestions, lexical explanation, explicit memory selection, invalid/missing IDs, and proof that suggestions do not create experiment records.
- `node --check web/assets/app.js` and `git diff --check` passed.
- Isolated live API smoke test returned a suggestion for an explicitly selected memory and confirmed that no experiment record was created.
- Chrome headless loaded the research dashboard and rendered the explicit memory selector; full click-through browser interaction remains a follow-up check.

### Limitations

- Suggestions are template-based and may be generic; they do not use semantic embeddings or an LLM.
- The heuristic can miss relevant memories with different wording and can surface irrelevant lexical matches.
- User approval is required before a suggestion is registered; registered experiments remain planned until a user separately changes their status and records an outcome.


## Stage 12D — Human feedback analysis and progress reports

**Status:** Implemented; automated report tests and static checks passed.

### Delivered

- Added a local progress-report panel to the research dashboard.
- Report generation combines research goal and experiment statuses, manually entered outcomes, linked evaluation evidence availability, diagnostic quality flags, and human reviews saved in the current browser.
- Human reviews are matched to linked evidence by exact evaluation report ID and case ID. Unlinked browser reviews are not included in per-goal evidence feedback.
- Computes descriptive mean human scores for reviews matched to evidence, counts recurring diagnostic flags across available evidence links, and counts repeated terms in linked review notes.
- Exports the generated report as a Markdown file directly from the browser.
- Added deterministic tests for evidence matching, score aggregation, recurring diagnostic flags, repeated note terms, and exclusion of unlinked reviews.

### Interpretation and boundaries

- Goal and experiment statuses/outcomes are manually entered and are not independently verified.
- Human scores and notes remain in browser-local storage; the report is generated in the browser and is not uploaded or persisted on the API.
- Repeated note terms are simple lexical counts, not sentiment analysis, semantic interpretation, or automatic feedback classification.
- Scores are subjective and may be affected by case selection and review coverage.
- Evidence flags and structural/runtime outcomes do not establish reasoning quality, hypothesis truth, or model capability.
- The report does not modify goals, experiments, evidence, evaluation reports, or saved memories; it does not run inference or experiments.

### Validation

- node --check web/assets/progress-report.js and node --check web/assets/app.js passed.
- git diff --check passed.
- node tests/test_progress_report.js passed all 8 assertions.
- Full Python regression suite remains unchanged and is run alongside the new JavaScript report test.
- Live dashboard and API smoke checks are being completed before release.
