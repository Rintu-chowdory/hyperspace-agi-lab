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
