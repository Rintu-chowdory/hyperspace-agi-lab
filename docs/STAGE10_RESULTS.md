# Stage 10 — Deployment and Infrastructure

## Architecture and security boundary

The public site is a static landing page in `site/`, separate from the local research console in `web/`. Vercel should deploy only `site/` as its project root. The static page contains no API client, secrets, prompts, memory data, model output, evaluation reports, analytics, tracking scripts, or third-party runtime assets.

The interactive dashboard and Python API remain on Kali loopback (`127.0.0.1:8766`). Ollama and SQLite remain local. No tunnel, reverse proxy, port forwarding, or public API exposure is configured.

## Deployment status

Pending Vercel project linking and preview validation. Record the project ID, deployment URL, commit, build status, and verification checks only after Vercel confirms them. Production promotion requires a successful preview validation.
