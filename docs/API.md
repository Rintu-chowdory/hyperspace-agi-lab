# Local HTTP API

The API is a small standard-library HTTP server for local dashboard development. It binds to loopback only and does not add a cloud service or background daemon.

## Start

From the repository root:

    PYTHONPATH=src python3 -m hyperspace_lab.api_cli --host 127.0.0.1 --port 8765

Stop with Ctrl+C. The server is foreground-only and does not install or enable a system service.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Liveness response |
| GET | /api/status | Project/API status and safety mode |
| GET | /api/memories?limit=50&offset=0 | Read a bounded page of saved memories |
| GET | /api/memories?q=term&limit=50 | Search saved memory content and tags |
| GET | /api/memories/{id} | Read one saved memory |
| POST | /api/plans | Generate one validated, proposal-only plan |

Example health check:

    curl http://127.0.0.1:8765/health

Example memory list:

    curl 'http://127.0.0.1:8765/api/memories?limit=20'

Example plan request:

    curl -X POST http://127.0.0.1:8765/api/plans \
      -H 'Content-Type: application/json' \
      -d '{"goal":"Build a local research dashboard","model":"qwen2.5:0.5b","max_tokens":96,"timeout":45}'

Optional plan fields are memory_ids and requirements. Memory is included only when valid IDs are explicitly supplied. No memory is automatically injected.

## Safety and limits

- Only 127.0.0.1, localhost, or ::1 bind addresses are accepted. Public/LAN bind addresses are rejected.
- The API has no authentication layer because it is intended for loopback-only development. Do not expose it through a reverse proxy, tunnel, port-forward, or public deployment.
- Request bodies are limited to 16 KiB and must be JSON objects with Content-Type: application/json.
- Unknown request fields are rejected.
- Planner goal, model name, token count, timeout, memory IDs, and requirement count/length are bounded.
- Memory endpoints are read-only. This API does not create, update, export, or delete memories.
- Plan generation calls the existing local Ollama adapter; there is no cloud fallback.
- Plans are validated proposals only. No shell, Python, SQL, file, browser, or external action execution is available.
- Responses use Cache-Control: no-store; request bodies and memory contents are not written to server logs.
- The server is a development API, not a production-hardened multi-user service. It has no TLS, authentication, rate limiting, or cross-origin browser policy.

Stage 8 will add further dashboard-facing status and evaluation endpoints only after their data contracts and privacy boundaries are reviewed.


## Stage 8 initial smoke test

On 2026-12-29, the API was started locally on port 18765 and the following requests returned HTTP 200: `/health`, `/api/status`, and `/api/memories?limit=2`. The memory endpoint returned the existing local entry without modifying it. The server was then stopped. Planner inference was not triggered by this smoke test, avoiding another model load after the Stage 7D resource-constrained attempt; the planner endpoint is covered by offline tests with a fake planner.
