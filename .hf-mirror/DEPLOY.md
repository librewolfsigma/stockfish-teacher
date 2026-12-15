# Deploying the HTTP API (Docker → snapdeploy.dev)

`teacher/server.py` wraps the review pipeline behind a small JSON API.
The Docker image builds Stockfish itself from the official repo at a
pinned ref (the binary is not tracked in git), installs the package
with the `[serve]` extra, and runs `teacher-serve` as a non-root user.

## The API

| endpoint | body | notes |
| --- | --- | --- |
| `GET /health` | — | engine-binary check; cheap, used by probes |
| `POST /v1/review` | `{"pgn": "...", "time_s": 0.4, "adaptive": false, "guard": true}` | full move-by-move review per game |
| `POST /v1/bestmove` | `{"fen": "...", "depth": 14}` | one position, structured move + eval |

```bash
curl -s localhost:8000/v1/review -H 'content-type: application/json' \
  -d '{"pgn": "1. e4 e5 2. Nf3 Nc6 3. Bb5 *", "time_s": 0.4}'
```

Request budgets are capped server-side (`time_s ≤ 2.0`, `depth ≤ 18`)
so one client cannot hold the shared engine lock on a small box.

## Path A — connect the GitHub repo (simplest)

1. SnapDeploy → **New service** → connect `librewolfsigma/stockfish-teacher`.
2. It auto-detects the `Dockerfile` and builds on AWS.  The build
   clones Stockfish at `SF_REF` (default `sf_19`, the repo's audited
   engine — docs/RELEASE_CHECKLIST.md; verified 2026-12-13: `sf_19`
   exists upstream and is the latest stable tag).  Override with
   `--build-arg SF_REF=<tag>` for a newer one.
3. Exposed port: `8000` (the container honors the platform's `PORT`
   env when injected).  Custom domain: `teacher.<yourdomain>` etc.
4. Set the env vars below if you deviate from the defaults.

## Path B — deploy the GHCR image

Push to `main` runs `.github/workflows/docker.yml`, which builds and
pushes `ghcr.io/<owner>/stockfish-teacher:latest` (and semver tags on
`v*` releases).  In SnapDeploy choose **Name a public image** and paste
that ref.  (Private GHCR images need registry credentials on the plan
that supports them — public is the zero-config path.)

## Sizing knobs (env vars)

| var | default | note |
| --- | --- | --- |
| `TEACHER_THREADS` | `1` | free tier is 0.25 vCPU — leave at 1 |
| `TEACHER_HASH_MB` | `64` | raise on ≥2 GB plans (256 is a good value) |
| `TEACHER_TIME_S` | `0.4` | the review budget per move |
| `PORT` | `8000` | platform-injected |

Free tier caveats: 512 MB RAM (keep `TEACHER_HASH_MB` small), the
container **sleeps after 15 min idle** and wakes in ~60–90 s (first
review after a nap is slow), and 100 h/month of runtime.  The
`$12/mo` Always-On Small removes the sleep if the API needs to be
responsive.

## License note

Stockfish is **GPLv3**.  Private/self deployments are fine; if you
distribute the image publicly, offer the corresponding source — the
build stage clones the official repo at the pinned ref, so pointing
users at `github.com/official-stockfish/Stockfish` satisfies it.

## What was verified here

The sandbox has no Docker daemon, so the IMAGE is not built here; the
API layer IS verified end-to-end locally (uvicorn + curl against
`/health`, `/v1/review`, `/v1/bestmove` with a real engine).  The
Dockerfile follows the same install steps (`pip install ".[serve]"` +
`STOCKFISH_PATH`), and the first real build happens on SnapDeploy's
builder or in the GHCR workflow.
