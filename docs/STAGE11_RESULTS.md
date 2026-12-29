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
