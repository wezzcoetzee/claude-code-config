#!/usr/bin/env bash
# Measure an image before/after optimisation.
# Usage: measure.sh <context-dir> <tag> [Dockerfile] [touch-file]
#   touch-file: a source file to modify for the cache test (default: first *.go/*.js/*.ts/*.py found)
# Needs: docker (BuildKit). Leaves the image built; removes its own test container.
set -euo pipefail

CTX=${1:?context dir}; TAG=${2:?image tag}; DF=${3:-$CTX/Dockerfile}; TOUCH=${4:-}
hr() { printf '\n== %s ==\n' "$1"; }

hr "Clean build"
start=$(date +%s.%N)
DOCKER_BUILDKIT=1 docker build -q -f "$DF" -t "$TAG" "$CTX" >/dev/null
printf 'build time: %.1fs\n' "$(echo "$(date +%s.%N) - $start" | bc)"

hr "Size"
docker image ls "$TAG" --format 'size: {{.Size}}'
docker image inspect "$TAG" --format 'bytes: {{.Size}}'

hr "Largest layers"
docker history --format '{{.Size}}\t{{.CreatedBy}}' "$TAG" | grep -v '^0B' | cut -c1-140 | head -15

hr "Rebuild after a one-line source change (cache test)"
if [ -z "$TOUCH" ]; then
  TOUCH=$(find "$CTX" -type f \( -name '*.go' -o -name '*.ts' -o -name '*.js' -o -name '*.py' -o -name '*.rs' -o -name '*.java' \) \
          -not -path '*/node_modules/*' -not -path '*/.git/*' | head -1 || true)
fi
if [ -n "$TOUCH" ]; then
  cp "$TOUCH" "$TOUCH.bak.measure"
  printf '\n' >> "$TOUCH"
  start=$(date +%s.%N)
  DOCKER_BUILDKIT=1 docker build -f "$DF" -t "$TAG" "$CTX" --progress=plain 2>&1 | grep -E 'CACHED|DONE' | tail -8 || true
  printf 'rebuild time: %.1fs (touched %s)\n' "$(echo "$(date +%s.%N) - $start" | bc)" "$TOUCH"
  mv "$TOUCH.bak.measure" "$TOUCH"
else
  echo "no source file found to touch; pass one as the 4th argument"
fi

hr "Runtime user"
u=$(docker image inspect "$TAG" --format '{{.Config.User}}')
echo "Config.User: ${u:-<empty> (root!)}"

hr "Entrypoint / Cmd"
docker image inspect "$TAG" --format 'Entrypoint: {{json .Config.Entrypoint}}  Cmd: {{json .Config.Cmd}}'

hr "Stop time (SIGTERM handling)"
cid=$(docker run -d --rm "$TAG" 2>/dev/null || true)
if [ -n "$cid" ]; then
  sleep 2
  if [ "$(docker inspect -f '{{.State.Running}}' "$cid" 2>/dev/null)" = "true" ]; then
    start=$(date +%s.%N)
    docker stop "$cid" >/dev/null
    printf 'docker stop took: %.1fs  (≈10s+ means SIGTERM is being ignored)\n' "$(echo "$(date +%s.%N) - $start" | bc)"
  else
    echo "container exited on its own (needs env/args to run?) — test stop time manually"
  fi
else
  echo "could not start container — test manually"
fi

hr "Secret-looking strings in history"
docker history --no-trunc --format '{{.CreatedBy}}' "$TAG" | grep -iE 'token|secret|passw|api_?key|private_?key|BEGIN [A-Z ]*KEY' \
  && echo "⚠️  review the lines above" || echo "none found"

hr "Vulnerability scan (if available)"
if docker scout version >/dev/null 2>&1; then docker scout quickview "$TAG" || true
elif command -v trivy >/dev/null; then trivy image --quiet --severity HIGH,CRITICAL "$TAG" | tail -20 || true
else echo "install docker scout or trivy to scan"; fi
