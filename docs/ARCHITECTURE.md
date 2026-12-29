# Architecture

## Design goal

A small, inspectable, local-first research environment. Components exchange bounded structured data; model-generated text is treated as untrusted proposal content and is never executed as code.

## Components and data flow

1. **Local model adapter** — sends bounded generation requests to an explicitly configured local/private Ollama endpoint. There is no hosted-provider fallback.
2. **Memory store** — stores user-supplied notes in a private SQLite database outside the repository by default. Retrieval is explicit; only memory IDs selected for a request can enter its prompt.
3. **Planner** — asks the local model for a constrained plan and validates its structure, fields, task count, and requirement mappings. It returns proposal data only.
4. **Evaluation runner** — runs a documented set of bounded planner prompts only when the user explicitly invokes the local evaluation CLI with `--run-live`. It records configuration and runtime/structural diagnostics; it does not run arbitrary experiment code.
5. **Research tracker** — stores goals, experiment metadata, evidence links, and immutable Stage 14 review decisions in the same private SQLite database. Registering an approved proposal creates a `planned` record only.
6. **Research intelligence** — computes deterministic summaries, heuristic priorities, comparable-run diagnostics, and template-based cycle proposals from recorded data. These analysis endpoints are read-only.
7. **Local API/dashboard** — serves the same-origin UI and API on loopback. The API exposes bounded data operations and local planner requests; it is not an authenticated multi-user service.
8. **Public landing page** — `site/` is a separate static Vercel deployment. It does not connect to the local API, Ollama, memory database, or evaluation reports.

Typical research flow:

User goal → local planner proposal → human review → explicit local evaluation run → evidence link → descriptive analysis → research-cycle draft → human edits and approves/rejects → optional one-time registration as a `planned` experiment → separate manual evaluation action.

## Security boundaries

- API bind addresses are restricted to loopback. No CORS access is enabled.
- The API has no authentication, TLS, or rate limiting. Do not tunnel, proxy, forward, or expose it to a LAN/public network.
- Request bodies, planner inputs, memory IDs, evaluation reports, and static assets have explicit bounds and validation.
- Evaluation history responses are redacted; raw reports stay local and are excluded from Git.
- Static dashboard files are served only from the fixed `web/` directory, with path containment checks, regular-file checks, a per-file size limit, restrictive content security policy, and `nosniff` headers.
- SQLite database directories/files are owner-restricted where POSIX permissions are supported. Data is not encrypted.
- No arbitrary command execution, generated-code execution, autonomous file editing, P2P participation, proxy/relay, wallet, staking, or distributed compute is implemented.

## Interpretation limits

Structural plan validity, exact-phrase checks, lexical search/suggestion scores, diagnostic flags, heuristic priority points, and repeated terms are not semantic reasoning measures. Human ratings are subjective and sample-dependent. Deterministic research-cycle drafts are templates, not autonomous discoveries. Nothing in this project demonstrates AGI or ASI.

See `docs/API.md` for endpoint contracts and `docs/LOCAL_SETUP.md` for local data handling.
