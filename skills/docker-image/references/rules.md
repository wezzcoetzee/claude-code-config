# The Ten Rules

Each rule gives the **why**, the **do / don't**, and **how to check it**. The order follows the video:
the cheapest wins come first and the structural changes later.

---

## R0 — Understand layers (the rule behind all the rules)

**Why:** Each `RUN`, `COPY` and `ADD` creates an immutable layer. The image is every layer added up.
A file deleted in a later layer still ships in the earlier one.

```dockerfile
# ❌ The 200 MB tarball is still in the image (layer 1), even though layer 3 "deletes" it
COPY big.tar.gz /tmp/
RUN tar -xzf /tmp/big.tar.gz -C /opt
RUN rm /tmp/big.tar.gz

# ✅ It never lands in a layer
RUN --mount=type=bind,source=big.tar.gz,target=/tmp/big.tar.gz \
    tar -xzf /tmp/big.tar.gz -C /opt
```

**Check:** `docker history <img>` shows each layer's size. Look for big layers followed by "cleanup"
layers.

---

## R1 — Use a `.dockerignore`

**Why:** `COPY . .` sends the whole build context: `.git`, `node_modules`, logs, local `.env` files,
test fixtures, build output. That bloats the image, busts the cache on irrelevant changes, and leaks
secrets.

**Do:** Add a `.dockerignore` next to the Dockerfile (or at the context root). Start from the
template in `templates.md` and add project-specific junk. Consider allow-list style (`*` then
`!src/`, `!go.mod` …) for tight control.

**Must exclude:** `.git`, `.env*`, `*.pem`, `*.key`, `id_rsa*`, `.npmrc`/`.pypirc` with tokens,
`node_modules`, `__pycache__`, `.venv`, `dist`/`build`/`target`, `*.log`, `coverage`, IDE folders,
`Dockerfile*`, `docker-compose*`.

**Check:** The context size printed on the first line of `docker build` (it should be small). Also run
`docker run --rm <img> ls -la /app` on images that have a shell.

---

## R2 — Order steps from least to most frequently changed

**Why:** The cache is invalidated from the first changed layer downward. If `COPY . .` comes before
`npm ci`, every code edit re-installs every dependency.

**Do:**
1. Base image and system packages
2. Copy **only** the dependency manifests (`go.mod go.sum`, `package.json package-lock.json`,
   `requirements.txt`/`poetry.lock`, `pom.xml`, `Cargo.toml Cargo.lock`, `Gemfile*`)
3. Install/download dependencies
4. `COPY` the source
5. Build

Add BuildKit **cache mounts** so even a cache miss reuses downloaded packages:

```dockerfile
RUN --mount=type=cache,target=/root/.npm npm ci
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build go build ...
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
```

**Check:** Edit one source file and rebuild. The dependency step should say `CACHED`.

---

## R3 — Install less, and clean up in the same `RUN`

**Why:** Package managers pull in "recommended" extras and leave indexes and caches behind. Cleaning
them in a separate `RUN` does nothing (see R0).

**Do:**
```dockerfile
# Debian/Ubuntu
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && rm -rf /var/lib/apt/lists/*
# Alpine
RUN apk add --no-cache ca-certificates
# Python
RUN pip install --no-cache-dir -r requirements.txt    # or use a cache mount
# Node (production deps only in the final image)
RUN npm ci --omit=dev && npm cache clean --force
```

**Don't:** Put `apt-get update` in its own `RUN` (a stale cached index causes install failures).
Don't install build tools (`build-essential`, `gcc`, `git`) in the final stage. Don't add a
"cleanup" `RUN` at the end.

**Check:** `docker history` shows no big package layer followed by a small `rm` layer.

---

## R4 — Pick the smallest base that actually works

Rough ladder, from largest to smallest: **full** (`golang:1.23`, `node:22`, `python:3.12`; hundreds of
MB to over 1 GB) → **slim** (`-slim`, Debian minus extras) → **alpine** (about 5 MB, musl) →
**distroless** (just the runtime, no shell or package manager) → **scratch** (empty).

**Do:** Use a full image to **build** and the smallest viable image to **run** (see R5).
- Go / Rust static binaries → `scratch` or `gcr.io/distroless/static-debian12:nonroot`
- glibc binaries (Rust default, C/C++) → `distroless/cc-debian12`
- Node → `node:<v>-slim` or `gcr.io/distroless/nodejs<v>-debian12`
- Python → `python:<v>-slim` (avoid alpine because of musl and wheels)
- Java → `eclipse-temurin:<v>-jre` / `-jre-alpine` or `distroless/java<v>-debian12`
- Static frontends → `nginxinc/nginx-unprivileged:<v>-alpine` (or any tiny static server)

**Check:** Compare `docker image ls` before and after. Make sure the app still starts, makes TLS calls
and handles time zones.

---

## R5 — Multi-stage builds: build in one image, ship from another

**Why:** Compilers, SDKs, dev dependencies, source code and caches are needed to *build*, not to
*run*. Multi-stage builds leave all of them behind. This is usually the biggest single drop; in the
video it took the image from hundreds of MB to single-digit MB.

**Do:**
```dockerfile
FROM golang:1.23 AS build
...
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app .

FROM scratch
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=build /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
```
- Name the stages (`AS build`, `AS deps`, `AS runtime`).
- `COPY --from=` only the artifacts: the binary, `dist/`, a venv, prod `node_modules`, or a jar.
- Strip binaries (`-ldflags="-s -w"` for Go, `strip`/`opt-level` and `strip = true` for Rust).
- Use `--target` to build intermediate stages (a test stage, or a `debug` stage that has a shell).

**Check:** The final stage has no compiler, no source tree and no dev dependencies.

---

## R6 — Keep secrets out of the image

**Why:** `ARG`/`ENV` values and copied files are stored in image metadata or layers. Anyone with the
image can read them with `docker history --no-trunc` or by extracting layers, even if you `rm` the file
later.

**Do:** Use BuildKit secret mounts. The secret is available during that one `RUN` and never written
to a layer.
```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
RUN --mount=type=secret,id=pip_token,env=PIP_INDEX_TOKEN pip install -r requirements.txt
RUN --mount=type=ssh git clone git@github.com:org/private.git
```
```bash
docker build --secret id=npmrc,src=$HOME/.npmrc --ssh default .
```
Runtime secrets (database passwords, API keys) come from the environment, orchestrator secrets or
mounted files at **run** time, never at build time.

**Don't:** `ARG NPM_TOKEN`, `ENV API_KEY=...`, `COPY .env .`, `COPY id_rsa ...`.

**Check:** `docker history --no-trunc <img> | grep -iE 'token|secret|password|key'` returns nothing.

---

## R7 — Don't run as root

**Why:** Root in the container is root on the host if there's ever an escape, and it can rewrite the
app's own files.

**Do:**
- distroless: `USER nonroot:nonroot` (uid 65532), or use the `:nonroot` tag.
- scratch: `USER 65532:65532` (numeric, because there's no `/etc/passwd`).
- Debian/Alpine: create a user, or use one the image already has (`node` in node images, `101` in
  nginx-unprivileged).
  ```dockerfile
  RUN useradd --system --uid 10001 --no-create-home app     # Debian
  RUN adduser -S -u 10001 app                                # Alpine
  USER 10001
  ```
- `COPY --chown=10001:10001` only for paths the app writes to. Leave code root-owned and read-only.
- Listen on a port of 1024 or higher (for example 8080).

**Check:** `docker inspect -f '{{.Config.User}}' <img>` is non-empty and not `root`/`0`.

---

## R8 — Let the app shut down cleanly (exec form and SIGTERM)

**Why:** `docker stop` sends SIGTERM to PID 1, waits 10 s, then sends SIGKILL. With shell form
(`CMD ./app`), PID 1 is `/bin/sh -c` and it doesn't forward the signal, so every stop takes about 11 s
and drops in-flight requests. In the video, the exec form took the stop time from 11 s to 1 s.

**Do:**
```dockerfile
ENTRYPOINT ["/app"]                 # exec form (JSON array)
CMD ["node", "dist/server.js"]      # not "npm start", which also swallows signals
```
- Make the app handle SIGTERM: stop accepting connections, finish in-flight requests, close DB pools,
  then exit. For example, Go `signal.NotifyContext` + `srv.Shutdown`, Node `process.on('SIGTERM')`,
  or gunicorn/uvicorn, which handle it already.
- Wrapper scripts end with `exec "$@"`.
- Use `docker run --init` or `tini` if the process forks children.
- `STOPSIGNAL` only if the app expects something other than SIGTERM (nginx uses SIGQUIT for graceful
  shutdown).

**Check:** `time docker stop <container>` takes about 1–2 s.

---

## R9 — Keep it fresh: pin, update, scan

**Why:** `FROM node:22` changes underneath you (non-reproducible), and an image nobody rebuilds
collects CVEs.

**Do:**
- Pin by tag **and** digest: `FROM node:22-slim@sha256:<digest>`
  (get it with `docker buildx imagetools inspect node:22-slim`).
- Never use `:latest` or an untagged `FROM`.
- Let a bot bump digests: **Renovate** (`"pinDigests": true`) or **Dependabot**
  (`package-ecosystem: docker`).
- Scan in CI: `docker scout cves <img>` or `trivy image --severity HIGH,CRITICAL <img>`.
- Rebuild on a schedule so base-image patches land even when the code doesn't change.

**Check:** Every `FROM` has `@sha256:`, and an update bot and a scan step exist in the repo.

---

## R10 — Housekeeping

- `COPY` over `ADD` (`ADD` auto-extracts archives and fetches URLs, which is surprising and
  uncacheable).
- One main process per container.
- `WORKDIR` instead of `RUN cd ...`.
- Put `# syntax=docker/dockerfile:1` at the top to get current BuildKit features.
- Add `HEALTHCHECK` (when the image has a tool to run it) or rely on the orchestrator's probes.
- OCI labels (`org.opencontainers.image.source`, `.revision`) help scanners and humans.
