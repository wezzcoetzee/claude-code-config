# Templates

Starting points that apply every rule. Replace the placeholders (`<...>`), pin each `FROM` to a
digest (R9), and adjust paths, ports and the entry command to the project. Every template assumes the
`.dockerignore` at the bottom of this file.

> Get a digest: `docker buildx imagetools inspect <image:tag>` → use `FROM <image:tag>@sha256:<digest>`.
> The digests are left out below so they don't go stale.

---

## Go → scratch (smallest; this is what the video ended at)

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/app ./cmd/<app>

FROM scratch
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
# COPY --from=build /usr/share/zoneinfo /usr/share/zoneinfo   # only if you use time zones
COPY --from=build /out/app /app
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/app"]
```
Want a safer default with almost the same size? Use `FROM gcr.io/distroless/static-debian12:nonroot`
instead of scratch and drop the cert copy and `USER` lines.

Graceful shutdown in Go:
```go
ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
defer stop()
go srv.ListenAndServe()
<-ctx.Done()
shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
defer cancel()
srv.Shutdown(shutdownCtx)
```

---

## Node.js (API/server)

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev

FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

FROM gcr.io/distroless/nodejs22-debian12:nonroot
WORKDIR /app
ENV NODE_ENV=production
COPY --from=deps  /app/node_modules ./node_modules
COPY --from=build /app/dist         ./dist
COPY package.json ./
EXPOSE 8080
CMD ["dist/server.js"]          # distroless node's entrypoint is already `node`
```
Need a shell? Use `node:22-slim` as the runtime with `USER node` and `CMD ["node", "dist/server.js"]`.
Never use `CMD npm start`. pnpm/yarn: swap the lockfile and the install command
(`pnpm install --frozen-lockfile --prod`, `yarn install --frozen-lockfile --production`).
Private registry: `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci`.

```js
process.on('SIGTERM', () => server.close(() => process.exit(0)));
```

---

## Next.js (standalone output)

Set `output: 'standalone'` in `next.config.js`.
```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM gcr.io/distroless/nodejs22-debian12:nonroot
WORKDIR /app
ENV NODE_ENV=production PORT=8080 HOSTNAME=0.0.0.0
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
EXPOSE 8080
CMD ["server.js"]
```
Distroless has no `node` on `PATH`, so a `node -e fetch(...)` health check fails on it. If your
platform needs one, use a slim runtime or the next template instead.

---

## Bun + Next.js

Standalone output, Prisma
client bundled into the server, the Prisma CLI only in a `migrator` stage (run it
before the release), non-root `bun` user. Set `output: "standalone"` in `next.config.ts`.
```dockerfile
# syntax=docker/dockerfile:1
FROM oven/bun:1-slim AS deps
WORKDIR /app
COPY package.json bun.lock ./
RUN --mount=type=cache,target=/root/.bun/install/cache bun install --frozen-lockfile

FROM oven/bun:1-slim AS build
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN bunx prisma generate && bun run build

# Runs `migrate deploy` before the release swaps; the runtime image never carries the CLI.
FROM oven/bun:1-slim AS migrator
WORKDIR /migrate
RUN --mount=type=cache,target=/root/.bun/install/cache bun add prisma@7 dotenv
COPY prisma ./prisma
COPY prisma.config.ts ./
USER bun
CMD ["bunx", "prisma", "migrate", "deploy"]

FROM oven/bun:1-slim
WORKDIR /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER bun
CMD ["bun", "server.js"]
```
`PORT` comes from the deploy environment, and the standalone server reads it. The runtime stage stays
last, so it is the default build target. This image has no `node`, so write
any health check with `bun -e`. Older projects may still have `bun.lockb`;
copy whichever lockfile exists. No Prisma: drop `bunx prisma generate` and the `migrator` stage.

---

## Python (web app)

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
# Only if wheels need compiling:
# RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

FROM python:3.12-slim
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY src/ ./src/
USER 10001
EXPOSE 8080
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "src.app:app"]
```
Keep the build and runtime bases identical (same Python minor version and distro) so the venv works.
For uv: copy `pyproject.toml uv.lock`, then
`RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev`.
Avoid alpine for Python (musl means slow source builds and bigger images).

---

## Java (Spring Boot / any fat jar)

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY mvnw pom.xml ./
COPY .mvn .mvn
RUN --mount=type=cache,target=/root/.m2 ./mvnw -q dependency:go-offline
COPY src src
RUN --mount=type=cache,target=/root/.m2 ./mvnw -q package -DskipTests \
 && cp target/*.jar /app.jar

FROM gcr.io/distroless/java21-debian12:nonroot
COPY --from=build /app.jar /app/app.jar
EXPOSE 8080
CMD ["/app/app.jar"]        # distroless java's entrypoint is `java -jar`
```
Gradle: copy `gradlew settings.gradle* build.gradle* gradle/`, then cache `/root/.gradle`.
Spring Boot handles SIGTERM if you set `server.shutdown=graceful`.

---

## Rust

```dockerfile
# syntax=docker/dockerfile:1
FROM rust:1 AS build
WORKDIR /src
COPY . .
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/src/target \
    cargo build --release && cp target/release/<app> /app

FROM gcr.io/distroless/cc-debian12:nonroot
COPY --from=build /app /app
EXPOSE 8080
ENTRYPOINT ["/app"]
```
For `scratch`, build for `x86_64-unknown-linux-musl` and copy the CA certs as in the Go template.
In `Cargo.toml`, `[profile.release] strip = true, lto = true` makes the binary smaller.

---

## Static frontend (React/Vue/Vite SPA)

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
# COPY nginx.conf /etc/nginx/conf.d/default.conf   # SPA fallback: try_files $uri /index.html;
EXPOSE 8080
```
This runs as uid 101 on port 8080. The base image already sets the exec-form CMD and the graceful
STOPSIGNAL.

---

## Entrypoint wrapper script (when you really need one)

```sh
#!/bin/sh
set -eu
# ... migrations, templating env into config, etc.
exec "$@"          # the app replaces the shell, becomes PID 1 and receives SIGTERM
```
```dockerfile
COPY --chmod=0755 docker-entrypoint.sh /usr/local/bin/
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["/app"]
```

---

## `.dockerignore` starter

```gitignore
# VCS & tooling
.git
.gitignore
.github
.gitlab-ci.yml
.vscode
.idea
*.swp

# Docker files themselves
Dockerfile*
docker-compose*
compose*.yml
.dockerignore

# Secrets — never send these to the build
.env
.env.*
!.env.example
*.pem
*.key
*.p12
id_rsa*
.npmrc
.pypirc
.aws
secrets/

# Dependencies & build output (rebuilt inside the image)
node_modules
.venv
venv
__pycache__
*.pyc
.pytest_cache
.mypy_cache
dist
build
target
.next
out
coverage
.nyc_output

# Logs & OS junk
*.log
logs
tmp
.DS_Store
Thumbs.db

# Docs/tests (remove these lines if the build needs them)
docs
*.md
!README.md
```
Remove `dist`/`build` from the ignore list only if the Dockerfile copies prebuilt artifacts instead of
building them.

---

## CI snippets (R9)

Renovate (`renovate.json`):
```json
{ "extends": ["config:recommended"], "docker": { "pinDigests": true } }
```

Dependabot (`.github/dependabot.yml`):
```yaml
version: 2
updates:
  - package-ecosystem: docker
    directory: "/"
    schedule: { interval: weekly }
```

Scan step (GitHub Actions):
```yaml
- uses: aquasecurity/trivy-action@master   # pin to a release tag or SHA in real use
  with:
    image-ref: my-app:${{ github.sha }}
    severity: HIGH,CRITICAL
    exit-code: "1"
```
