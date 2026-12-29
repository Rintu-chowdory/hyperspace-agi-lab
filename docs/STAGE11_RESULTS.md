# Stage 11A — Memory version history

**Status:** Implemented and covered by offline regression tests.

## Delivered

- Added `memory_revisions` to the existing SQLite database. Schema creation is automatic and backward-compatible with existing databases; no existing memory rows are rewritten.
- A real content/tag update first snapshots the previous state in the same transaction. No-op updates create no revision.
- Added optimistic concurrency through `expected_updated_at`; stale edits fail with a conflict instead of overwriting a newer edit. Memory timestamps now include microseconds for reliable rapid-update tokens.
- Added `GET /api/memories/{id}/history`, `PUT /api/memories/{id}`, and CLI `edit` / `history` commands.
- Added tests for revision persistence, tag/content snapshots, no-op updates, stale update rejection, API history, API updates, and conflict responses.

## Privacy and safety

- The database remains in the existing private per-user data directory, outside Git. No private memory content or revision data is committed.
- The API remains loopback-only. No tunnel, public endpoint, LAN bind, authentication claim, or cloud memory sync was added.
- Memory remains explicit context: version history is not automatically injected into model prompts.
- No Ollama service/configuration, n8n workflow, or KI telephone assistant process was changed.

## Validation

- Baseline before changes: 68/68 tests passed using `PYTHONPATH=src python3 -m unittest discover -s tests -v`.
- Stage 11A adds focused tests for memory revision and API update/history behaviour. Final full-suite validation: 74 tests passed, including the new Stage 11A regression cases.
- No live model inference was run; this feature does not require model generation.

## Limitations / next steps

The current dashboard still displays memories read-only; edit/history controls and a deliberate restore workflow remain for Stage 11B. Browser-local human review annotations are not yet portable.


# Stage 11B — Dashboard editing and review portability

**Status:** Implemented; automated tests and static checks passed.

## Delivered

- Memory cards now offer an inline editor for content and comma-separated tags. Saving uses the `updated_at` concurrency token and preserves the previous state.
- The dashboard can load up to 100 prior revisions and restore a selected revision after an explicit confirmation. The current state is preserved as another revision, so restore is reversible.
- Added `POST /api/memories/{id}/restore`, with strict input validation, ownership-by-memory-ID checks, and HTTP 409 stale-state conflicts.
- Human review annotations can be exported to a versioned JSON file and imported into browser localStorage. Imports validate the complete file before writing; existing review keys are never overwritten.
- Original evaluation reports remain unchanged. Review scores remain subjective browser-local annotations and are not represented as model quality metrics.

## Validation

- Full suite: 77 tests passed.
- `node --check web/assets/app.js`, Python compilation, and `git diff --check` passed.
- Live browser interaction acceptance testing remains to be completed.

## Privacy boundary

- Memory records and revisions remain in the private SQLite database. Review annotations remain in the current browser profile unless the user explicitly exports them.
- The dashboard/API remain loopback-only. No public deployment of the private dashboard, memory content, reviews, or API was made.
- No Ollama service/configuration, n8n workflow, or KI telephone assistant process was changed.

# Stage 11C — Review history and cross-run analytics

**Status:** Implemented; automated regression and live dashboard-load checks passed.

## Delivered

- Human review saves now append a timestamped score-and-notes snapshot to browser-local history, retaining the latest 100 revisions per report/case while preserving the existing latest-review key for compatibility.
- Review export format is now version 2 and includes available per-case review history. Import accepts both version 1 and version 2; validates the full file before writing; imports history only when the corresponding local history key does not already exist; and never overwrites an existing current-review key.
- Added local dashboard analytics grouped by evaluation run and model, showing unweighted mean human score and the number of scored cases.
- Analytics explicitly label scores as subjective browser-local annotations and warn that differing cases or review coverage may not be directly comparable. Existing structural/runtime comparison remains separate.
- The analytics refresh after loading evaluation reports, saving a review, and importing reviews.

## Validation

- Full regression suite: 77/77 tests passed.
- `node --check web/assets/app.js`: passed.
- `python3 -m compileall -q src tests`: passed.
- `git diff --check`: passed.
- Live local API `/health`: HTTP 200; evaluation endpoint reports 13 local reports.
- Headless Chrome loaded the dashboard and rendered the new “Cross-run score comparison” section.
- No model inference was run.

## Privacy and interpretation

- Review scores and history remain in the browser's localStorage; they are not sent to the API or Vercel.
- Export files are user-controlled JSON files. Imports are validated and do not overwrite existing current review entries.
- Means are descriptive summaries of the available human scores, not calibrated metrics, semantic validation, or objective model rankings.
- The public Vercel site remains the isolated static `site/` landing page. No private dashboard/API, local memories, review data, or model endpoint was published.
- No Ollama service/configuration, n8n workflow, KI telephone assistant, or Kali Monitor Agent was changed.

## Remaining work

- Interactive browser acceptance of save/import/export flows across separate browser profiles remains a manual follow-up.
- More rigorous cross-run comparisons require consistent case sets and review coverage; the current UI surfaces sample counts and avoids claims of statistical significance.


# Stage 11D — Explainable memory retrieval diagnostics

**Status:** Implemented; automated tests and static checks passed.

## Delivered

- Preserved the existing /api/memories?q=... substring search and its newest-first ordering for compatibility.
- Added GET /api/memories/search?q=...&limit=..., a separate deterministic lexical ranking endpoint.
- Ranking components are explicit: +100 for an exact case-folded query phrase in content, up to +50 for query-token coverage in content, and up to +30 for query-token coverage in tags. Ties are ordered by descending memory ID.
- API responses include score components, matched fields, matched terms, query terms, content/tag coverage, the ranking version, and memory_injection: false.
- The local dashboard displays relevance points, matched fields/terms, and coverage alongside each ranked result.
- Added a CLI explain command to inspect ranking diagnostics from the terminal.

## Interpretation and boundaries

- These are transparent lexical heuristics, not probabilities, embeddings, semantic similarity, or evidence that a memory is factually relevant.
- Search diagnostics only read and rank stored memories. They do not alter memory records, generate prompts, or inject memory into planner context.
- Planner context continues to use only memory IDs explicitly selected by the user.
- The existing simple search endpoint remains available and unchanged.

## Validation

- Full regression suite: 82/82 tests passed.
- JavaScript syntax, Python compilation, and git diff --check: passed.
- Added API validation tests for missing, punctuation-only, duplicate, unknown, and out-of-range query parameters.
- No model inference was run.
