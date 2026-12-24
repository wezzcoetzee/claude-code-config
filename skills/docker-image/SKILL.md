---
name: docker-image
description: Use when writing or reviewing a Dockerfile, or when an image is too big, slow to rebuild, runs as root, takes ~10 s to stop, or is asked to be optimized, slimmed down, hardened or brought up to Docker best practices.
---

# Docker Image

A repeatable process for taking any project's Docker image from "it works" to small, fast-to-rebuild,
secret-free, non-root and cleanly stoppable. It is based on the walkthrough "Docker Image BEST
Practices - From 1.1GB to 8MB" (a Go server shrunk from 1.1 GB to under 8 MB). It also draws on Docker's
own build best-practices docs.

The ten rules live in `references/rules.md`. Language-specific Dockerfiles live in
`references/templates.md`. Read both before changing a Dockerfile.

Size never outranks what the deploy platform expects: bind to `0.0.0.0`, listen on `$PORT`, serve the
health path, keep migrations idempotent.

## Core idea (keep this in mind for every change)

An image is a **stack of read-only layers**. Every `RUN`, `COPY` and `ADD` adds a layer, and a layer can
only ever *add* bytes. Deleting a file in a later step hides it but does not remove it from the image.
So size is won by **never putting things in** (a .dockerignore, fewer packages, a smaller base,
multi-stage builds), not by deleting them afterwards. Build speed is won by **ordering layers so
the cache survives** ordinary code changes.

## Workflow

Follow these steps in order. Do not skip measuring: every claim in the final report must be a number
you saw.

### 1. Inventory
- Find every `Dockerfile*`, `.dockerignore`, `compose*.yml` and CI file that builds images.
- Identify the language/runtime, how it's built, what the final process is, which port it listens on,
  and whether it needs a shell, CA certificates, timezone data, or native libraries (CGO, glibc, etc.)
  at runtime.

### 2. Measure the baseline
If Docker is available, run `scripts/measure.sh <context-dir> <tag> [Dockerfile]`. It records:
- the image size and the largest layers (`docker history`)
- the rebuild time after touching one source file (cache effectiveness)
- the runtime user
- how long `docker stop` takes (≈10–11 s means SIGTERM isn't reaching the app)
- any secret-looking strings in the layer history

If Docker isn't available, say so and continue with the static audit only.

### 3. Audit
Run `python3 scripts/audit_dockerfile.py <path/to/Dockerfile>`. It checks the Dockerfile and the
neighbouring `.dockerignore` against the ten rules and prints findings with line numbers and fixes.
It is a heuristic, so read the Dockerfile yourself too. In particular, check rules it can't see,
such as whether the app actually handles SIGTERM.

### 4. Apply fixes in this order
Cheap, safe wins first, then structural changes. Rebuild and re-measure after each group so a
regression is easy to pin to one change.

1. `.dockerignore` (R1)
2. Layer order for cache (R2)
3. Install less and clean up in the same `RUN` (R3)
4. Smaller base image (R4)
5. Multi-stage build (R5). This is usually the biggest win. Start from the matching template in
   `references/templates.md`.
6. Build secrets via secret mounts (R6)
7. Non-root user (R7)
8. Exec-form `CMD`/`ENTRYPOINT` and graceful shutdown (R8)
9. Pin by digest, automate updates, scan (R9)

R10 (housekeeping: `COPY` over `ADD`, one process per container, labels) can go wherever it fits.

### 5. Verify (required)
- The image builds from a clean cache: `docker build --no-cache`.
- The container starts and serves its health/main endpoint.
- `docker image ls` size beats the baseline. Record both.
- A one-line source change rebuilds without re-downloading dependencies.
- `docker run --rm --entrypoint id <img>` (or `docker inspect -f '{{.Config.User}}'` for images with
  no shell) is not root.
- `time docker stop <container>` takes about 1–2 s, not about 10.
- `docker history --no-trunc <img>` shows no secrets.
- A scan runs: `docker scout cves <img>` or `trivy image <img>`.

### 6. Report
Give a before/after table (size, rebuild time, stop time, user, CVE count if scanned). List each
change with the rule it applies. Flag anything you could not verify.

## Gotchas (check before choosing a base)

- **scratch** has nothing: no shell, no CA certs, no `/etc/passwd`, no tzdata. Copy certs and tzdata in
  from the build stage if the app makes TLS calls or uses time zones. Use a numeric `USER`. Only
  static binaries work (Go with `CGO_ENABLED=0`, Rust with musl).
- **distroless** has CA certs, tzdata and a `nonroot` user (uid 65532), but no shell. Use the `:debug`
  tag temporarily if you need to poke around. Pick the right variant: `static` (Go/Rust static),
  `base`/`cc` (glibc and libgcc), `nodejs*`, `python3`, `java*`.
- **alpine** uses musl. Python wheels often have to compile from source (slow and large), and some glibc
  binaries won't run. Prefer `-slim` (Debian) for Python and anything with native deps.
- **Non-root** processes can't bind ports below 1024 and can't write to root-owned paths. Listen on
  8080+, and `chown` (or `COPY --chown`) only the directories the app writes to.
- **Shell-form CMD** (`CMD npm start`, `CMD ./app`) makes `/bin/sh` PID 1. It won't forward SIGTERM,
  so Docker waits 10 s and then sends SIGKILL. `npm start` has the same problem. Run `node` directly.
- **Entrypoint scripts** must end with `exec "$@"` (or `exec ./app`) so the app replaces the shell.
- If the app spawns child processes, run with `docker run --init` (or add `tini`) so zombies get reaped.
- Don't break things for size. If the team relies on `docker exec ... sh` for debugging, say so, and
  offer a `-debug` target instead of silently removing the shell.
