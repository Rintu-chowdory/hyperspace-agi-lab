# Stage 9 — Research Dashboard

## Initial implementation

The project now includes a responsive, dependency-free dashboard in `web/`, served by the existing loopback-only Python API on the same origin. The dashboard provides:

- Live API health and runtime status.
- Memory and evaluation counts.
- Planner form with model, token budget, timeout, requirements, and explicit memory-ID selection.
- Proposal rendering that labels output as unexecuted and requiring human review.
- Read-only memory browser and content/tag search.
- Redacted evaluation list and detail views with case status, duration, requirement-check status, quality flags, and human-scoring status.
- Recent-run comparison chart for structurally valid versus failed cases.
- Human review UI with a 0–10 score and up to 500 characters of notes per case. Reviews are stored in browser localStorage on the current device only; they do not modify reports or sync to another device.

## Security and privacy

- API remains bound to loopback only; default port is 8766.
- Dashboard and API share one origin; no CORS exception is added.
- No analytics, external scripts, fonts, images, or CDN dependencies.
- Static files are served only from the project `web/` directory, with path containment, symlink rejection, and a 1 MiB file limit.
- Static responses use a restrictive content-security policy and `nosniff`.
- Memory and evaluation reads remain read-only. Planner inference occurs only after an explicit form submission.
- No plan execution or external action is provided.

## Validation

## Verification results

- Full Python test suite: **68/68 passed**.
- `python3 -m compileall -q src tests`: passed.
- `node --check web/assets/app.js`: passed.
- `git diff --check`: passed.
- Live HTTP checks on `127.0.0.1:8766`: `/`, `/assets/styles.css`, `/assets/app.js`, `/health`, `/api/status`, `/api/memories?limit=1`, and `/api/evaluations?limit=1` all returned HTTP 200.
- Headless Chrome rendered the overview and evaluation comparison view successfully; screenshots were captured locally for visual inspection. The evaluation view displayed 13 reports and correctly distinguished valid (green) from failed (red) cases. The chart uses CSS classes rather than inline styles so it works under the restrictive content-security policy.
- Existing Kali Monitor Agent on port 8765 remained untouched.
- No live planner inference was triggered during dashboard validation.

No production deployment is part of Stage 9. Browser-level automated interaction tests and a portable/exportable review workflow remain open. Local browser smoke testing verifies the comparison view and review controls render; the score-save interaction and browser-local persistence still require an end-to-end user interaction test. No report data is changed by the scoring UI.
