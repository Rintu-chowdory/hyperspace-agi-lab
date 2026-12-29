# Stage 10 — Deployment and Infrastructure

## Architecture and security boundary

The public site is a static landing page in `site/`, deployed independently from the private local research console in `web/`. Vercel project root is `site/`. The public page contains no API client, secrets, prompts, memory data, model output, evaluation reports, analytics, tracking scripts, or third-party runtime assets.

The interactive dashboard and Python API remain on Kali loopback (`127.0.0.1:8766`). Ollama and SQLite remain local. No tunnel, reverse proxy, port forwarding, or public API exposure is configured.

## Vercel deployment

- Project: `hyperspace-agi-lab`
- Project ID: `prj_MEZhhTCIIRGjMSP1U2p8oki0x5Q8`
- Git repository: `Rintu-chowdory/hyperspace-agi-lab`
- Production branch: `main`
- Root directory: `site/`
- Verified production domain: https://hyperspace-agi-lab.vercel.app/
- Initial deployed commit: `236ef9f` (`Add isolated public site for Vercel deployment`)
- Initial deployment ID: `dpl_CKREVkTuyia873P5UAhPM5hrVA9U`
- Initial deployment state: `READY`

## Live verification

- Public landing page returned HTTP 200 and the expected project headline and content.
- `/styles.css` returned HTTP 200 with `text/css`.
- Public `/api/status`, `/api/memories`, and `/api/plans` paths returned HTTP 404; the private API was not deployed.
- Vercel confirmed the production domain is verified.
- No environment variables or secrets were required for the static site.
- The local API and Ollama configuration were not changed.

The project is linked to GitHub `main`; subsequent pushes can trigger automatic deployments. A new deployment after the documentation update should be checked before recording its final commit.
