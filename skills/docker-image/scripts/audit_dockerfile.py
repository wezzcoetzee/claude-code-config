#!/usr/bin/env python3
"""Static audit of a Dockerfile (and its .dockerignore) against the docker-image skill's rules.

Usage: python3 audit_dockerfile.py path/to/Dockerfile [--context DIR] [--json]

Heuristic only: it flags likely problems with a line number and a fix. Read the Dockerfile too.
Exit code: 0 = no HIGH findings, 1 = at least one HIGH finding, 2 = usage error.
"""
import argparse
import json
import os
import re
import sys

SEV_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}

DEP_MANIFESTS = r"(go\.mod|go\.sum|package(-lock)?\.json|yarn\.lock|pnpm-lock\.yaml|requirements[^ ]*\.txt|" \
                r"pyproject\.toml|poetry\.lock|uv\.lock|Pipfile(\.lock)?|pom\.xml|build\.gradle(\.kts)?|" \
                r"settings\.gradle(\.kts)?|Cargo\.(toml|lock)|Gemfile(\.lock)?|composer\.(json|lock)|mix\.(exs|lock)|" \
                r"\*\.csproj|[\w.-]+\.csproj|packages\.lock\.json)"
DEP_INSTALL = re.compile(
    r"\b(npm (ci|install|i)\b|yarn( install)?\b|pnpm (install|i)\b|pip3? install|uv (sync|pip)|poetry install|"
    r"pipenv install|go mod download|go build|cargo (build|fetch)|mvnw?\b|gradlew?\b|bundle install|"
    r"composer install|mix deps\.get|dotnet restore)")
SECRET_NAME = re.compile(r"(SECRET|TOKEN|PASSW(OR)?D|PASS\b|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY|CREDENTIAL|AUTH)", re.I)
SECRET_FILES = re.compile(r"(\.env\b|\.npmrc|\.pypirc|id_rsa|id_ed25519|\.pem\b|\.key\b|credentials|\.aws|\.ssh)", re.I)
SMALL_BASE = re.compile(r"(slim|alpine|distroless|scratch|busybox|chainguard|wolfi|minimal|micro|ubi\d*-minimal|"
                        r"nginx-unprivileged|-jre)", re.I)
BUILD_TOOL_BASE = re.compile(r"^(docker\.io/)?(library/)?(golang|rust|maven|gradle|eclipse-temurin:[^ ]*jdk|"
                             r"openjdk|mcr\.microsoft\.com/dotnet/sdk|node|python|ruby|php|elixir)\b", re.I)


def logical_lines(text):
    """Join backslash continuations; yield (start_line_no, instruction, args)."""
    out, buf, start = [], "", None
    escape_re = re.compile(r"\\\s*$")
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\n")
        stripped = line.strip()
        if not buf and (not stripped or stripped.startswith("#")):
            continue
        if buf and stripped.startswith("#"):
            continue  # comment inside a continuation
        if start is None:
            start = i
        if escape_re.search(line):
            buf += escape_re.sub(" ", line)
            continue
        buf += line
        parts = buf.strip().split(None, 1)
        if parts:
            out.append((start, parts[0].upper(), parts[1] if len(parts) > 1 else ""))
        buf, start = "", None
    if buf.strip():
        parts = buf.strip().split(None, 1)
        out.append((start, parts[0].upper(), parts[1] if len(parts) > 1 else ""))
    return out


class Audit:
    def __init__(self, dockerfile, context):
        self.path = dockerfile
        self.context = context
        self.findings = []
        with open(dockerfile, encoding="utf-8", errors="replace") as f:
            self.text = f.read()
        self.lines = logical_lines(self.text)

    def add(self, sev, rule, line, msg, fix):
        self.findings.append({"severity": sev, "rule": rule, "line": line, "message": msg, "fix": fix})

    # ---- stage split ----
    def stages(self):
        stages, cur = [], None
        for ln, ins, args in self.lines:
            if ins == "FROM":
                cur = {"line": ln, "from": args, "instr": []}
                stages.append(cur)
            elif cur is not None:
                cur["instr"].append((ln, ins, args))
        return stages

    def run(self):
        stages = self.stages()
        if not stages:
            self.add("HIGH", "R0", 1, "No FROM instruction found.", "Is this a Dockerfile?")
            return self
        self.check_dockerignore()
        self.check_froms(stages)
        self.check_multistage(stages)
        for idx, st in enumerate(stages):
            final = idx == len(stages) - 1
            self.check_order(st)
            self.check_runs(st, final)
            self.check_secrets(st)
            self.check_add(st)
        self.check_user(stages[-1])
        self.check_cmd(stages[-1])
        return self

    # R1
    def check_dockerignore(self):
        candidates = [os.path.join(self.context, ".dockerignore"),
                      self.path + ".dockerignore"]  # per-Dockerfile ignore (Dockerfile.dockerignore)
        found = next((c for c in candidates if os.path.isfile(c)), None)
        copies_all = re.search(r"^\s*(COPY|ADD)\s+(--\S+\s+)*\.\s", self.text, re.M | re.I)
        if not found:
            self.add("HIGH" if copies_all else "MEDIUM", "R1", 0, "No .dockerignore in the build context.",
                     "Add one (see templates.md). It must exclude .git, .env*, keys, node_modules, build output, logs.")
            return
        with open(found, encoding="utf-8", errors="replace") as f:
            entries = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
        if entries and entries[0] == "*":
            return  # allow-list style; trust it
        joined = "\n".join(entries)
        missing = [name for name, pat in [(".git", r"(^|/)\.git/?$"), (".env", r"\.env"),
                                          ("node_modules", r"node_modules"), ("*.log", r"\.log|logs")]
                   if not re.search(pat, joined, re.M)]
        relevant = []
        for m in missing:
            if m == "node_modules" and not os.path.exists(os.path.join(self.context, "package.json")):
                continue
            relevant.append(m)
        if relevant:
            self.add("MEDIUM", "R1", 0, f".dockerignore does not exclude: {', '.join(relevant)}",
                     "Add those patterns so they never reach the build context.")

    # R4 + R9
    def check_froms(self, stages):
        names = set()
        for i, st in enumerate(stages):
            args = re.sub(r"--platform=\S+\s*", "", st["from"]).strip()
            m = re.match(r"(\S+)(\s+AS\s+(\S+))?", args, re.I)
            image = m.group(1) if m else args
            if m and m.group(3):
                names.add(m.group(3).lower())
            if image.lower() in names or image.lower() == "scratch" or image.startswith("$"):
                continue
            if "@sha256:" not in image:
                if image.endswith(":latest") or ":" not in image.split("/")[-1]:
                    self.add("HIGH", "R9", st["line"], f"Unpinned base image '{image}' (implicit or :latest).",
                             "Use an explicit version tag plus digest: image:tag@sha256:...")
                else:
                    self.add("LOW", "R9", st["line"], f"Base '{image}' is not pinned by digest.",
                             "Append @sha256:<digest> (docker buildx imagetools inspect) and let Renovate/Dependabot bump it.")
            if i == len(stages) - 1:
                if not SMALL_BASE.search(image):
                    sev = "HIGH" if BUILD_TOOL_BASE.search(image) else "MEDIUM"
                    self.add(sev, "R4", st["line"], f"Final stage runs on a full-size base '{image}'.",
                             "Run on slim/alpine/distroless/scratch; keep the full image only for the build stage.")

    # R5
    def check_multistage(self, stages):
        if len(stages) == 1:
            st = stages[0]
            builds = any(ins == "RUN" and DEP_INSTALL.search(a) for _, ins, a in st["instr"])
            if builds:
                self.add("HIGH", "R5", st["line"], "Single-stage build: compilers, dev deps and caches ship in the image.",
                         "Split into a build stage and a minimal runtime stage; COPY --from=build only the artifacts.")
        else:
            final = stages[-1]
            if not any(ins == "COPY" and "--from" in a for _, ins, a in final["instr"]):
                self.add("LOW", "R5", final["line"], "Final stage copies nothing from earlier stages.",
                         "Check the multi-stage split actually leaves build tooling behind.")

    # R2
    def check_order(self, st):
        broad_copy_line = None
        for ln, ins, args in st["instr"]:
            if ins in ("COPY", "ADD") and "--from" not in args:
                srcs = [a for a in args.split() if not a.startswith("--")][:-1]
                if any(s in (".", "./", "*") for s in srcs):
                    broad_copy_line = broad_copy_line or ln
                    continue
            if ins == "RUN" and broad_copy_line and DEP_INSTALL.search(args) and not re.search(r"\bgo build|cargo build|\brun build|package\b", args):
                self.add("HIGH", "R2", broad_copy_line,
                         "Whole source copied before installing dependencies: every code change re-installs them.",
                         "COPY only the dependency manifests first, install, then COPY the rest.")
                return
        # cache mounts suggestion
        for ln, ins, args in st["instr"]:
            if ins == "RUN" and DEP_INSTALL.search(args) and "--mount=type=cache" not in args:
                self.add("LOW", "R2", ln, "Dependency install without a BuildKit cache mount.",
                         "Add --mount=type=cache,target=<pkg cache dir> so cache misses still reuse downloads.")
                break

    # R3
    def check_runs(self, st, final):
        prev_heavy = False
        for ln, ins, args in st["instr"]:
            if ins != "RUN":
                continue
            a = args
            if re.search(r"apt-get\s+(-\S+\s+)*install", a):
                if "--no-install-recommends" not in a:
                    self.add("MEDIUM", "R3", ln, "apt-get install without --no-install-recommends.",
                             "Add --no-install-recommends.")
                if "apt-get update" not in a:
                    self.add("MEDIUM", "R3", ln, "apt-get install in a different RUN from apt-get update.",
                             "Run update && install && rm -rf /var/lib/apt/lists/* in one RUN.")
                if "/var/lib/apt/lists" not in a and "--mount=type=cache" not in a:
                    self.add("MEDIUM", "R3", ln, "apt lists not removed in the same RUN.",
                             "End the RUN with && rm -rf /var/lib/apt/lists/*")
                if final and re.search(r"\b(build-essential|gcc|g\+\+|make|git)\b", a):
                    self.add("MEDIUM", "R3", ln, "Build tools installed in the final stage.",
                             "Install them in a build stage only.")
            elif re.fullmatch(r"\s*apt-get\s+update\s*(-\S+\s*)*", a):
                self.add("MEDIUM", "R3", ln, "apt-get update in its own RUN (stale cache, wasted layer).",
                         "Combine with install and cleanup in one RUN.")
            if re.search(r"\bapk\s+(-\S+\s+)*add\b", a) and "--no-cache" not in a and "--mount=type=cache" not in a:
                self.add("MEDIUM", "R3", ln, "apk add without --no-cache.", "Use apk add --no-cache ...")
            if re.search(r"\bpip3?\s+install\b", a) and "--no-cache-dir" not in a and "--mount=type=cache" not in a \
                    and "PIP_NO_CACHE_DIR" not in self.text:
                self.add("LOW", "R3", ln, "pip install keeps its download cache in the layer.",
                         "Use --no-cache-dir or a cache mount on /root/.cache/pip.")
            if final and re.search(r"\bnpm (install|i)\b(?!.*--omit=dev)(?!.*--production)", a):
                self.add("MEDIUM", "R3", ln, "npm install in the final stage includes devDependencies.",
                         "Use npm ci --omit=dev (or copy prod node_modules from a deps stage).")
            # cleanup in a separate layer
            cmds = [c.strip() for c in re.split(r"&&|;", a) if c.strip()]
            if cmds and all(re.match(r"(rm|apt-get (clean|autoremove|purge)|apk del|yum clean|npm cache clean|pip cache purge)\b", c) for c in cmds):
                self.add("MEDIUM", "R3" if prev_heavy else "R0", ln,
                         "Cleanup in its own RUN: the files still exist in the earlier layer.",
                         "Move the cleanup into the same RUN that created the files (or use a mount).")
            prev_heavy = True

    # R6
    def check_secrets(self, st):
        for ln, ins, args in st["instr"]:
            if ins in ("ARG", "ENV"):
                for name in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*=?", args.split()[0] if ins == "ARG" else args):
                    if SECRET_NAME.search(name) and not re.search(r"_(FILE|PATH|URL|HOST|PORT|ID)$", name, re.I):
                        self.add("HIGH", "R6", ln, f"{ins} '{name}' looks like a secret; it is visible in docker history.",
                                 "Use RUN --mount=type=secret,id=... at build time, or inject at runtime.")
                        break
            if ins in ("COPY", "ADD") and "--from" not in args:
                srcs = [a for a in args.split() if not a.startswith("--")][:-1]
                if any(SECRET_FILES.search(s) and not s.endswith(".example") for s in srcs):
                    self.add("HIGH", "R6", ln, f"Copies a secret-looking file into a layer: {' '.join(srcs)}",
                             "Use a secret mount (build) or a runtime mount/env (run). Deleting it later doesn't help.")
            if ins == "RUN" and re.search(r"(https?://[^/\s]*:[^@\s]+@|--password[ =]\S|-p\S{4,}|Authorization:\s*\S+)", args):
                self.add("HIGH", "R6", ln, "Credentials appear inline in a RUN command.",
                         "Use RUN --mount=type=secret and read the secret from the mounted file/env.")

    # R10
    def check_add(self, st):
        for ln, ins, args in st["instr"]:
            if ins == "ADD":
                if re.search(r"https?://", args):
                    self.add("LOW", "R10", ln, "ADD from a URL (uncached, unverified).",
                             "Use ADD --checksum=sha256:... or RUN curl ... && verify in one step.")
                elif not re.search(r"\.(tar|tgz|tar\.gz|tar\.xz|tar\.bz2)\b", args) and "git@" not in args:
                    self.add("LOW", "R10", ln, "ADD used for plain files.", "Use COPY.")
            if ins == "RUN" and re.match(r"\s*cd\s+\S+\s*$", args):
                self.add("LOW", "R10", ln, "RUN cd has no effect on later steps.", "Use WORKDIR.")

    # R7
    def check_user(self, final):
        from_line = final["from"].lower()
        users = [(ln, a.strip()) for ln, ins, a in final["instr"] if ins == "USER"]
        implicit_nonroot = re.search(r"(:nonroot|nginx-unprivileged|chainguard)", from_line)
        if not users:
            if not implicit_nonroot:
                self.add("HIGH", "R7", final["line"], "Final stage has no USER: the app runs as root.",
                         "Add USER nonroot (distroless), USER 65532:65532 (scratch) or create a user (useradd/adduser).")
        else:
            ln, u = users[-1]
            if u.split(":")[0] in ("root", "0"):
                self.add("HIGH", "R7", ln, "Last USER is root.", "Switch to a non-root user after root-only setup.")

    # R8
    def check_cmd(self, final):
        for ins in ("ENTRYPOINT", "CMD"):
            items = [(ln, a) for ln, i, a in final["instr"] if i == ins]
            if not items:
                continue
            ln, a = items[-1]
            if not a.strip().startswith("["):
                self.add("HIGH", "R8", ln, f"{ins} in shell form: /bin/sh is PID 1 and swallows SIGTERM (~10s stop).",
                         f'Use exec form: {ins} ["binary", "arg"]')
            elif re.search(r'"(npm|yarn|pnpm)"\s*,\s*"(start|run)"', a):
                self.add("MEDIUM", "R8", ln, f"{ins} runs through npm/yarn, which doesn't forward signals reliably.",
                         'Run the runtime directly, e.g. CMD ["node", "dist/server.js"].')
            elif re.search(r'"(/bin/)?(ba)?sh"\s*,\s*"-c"', a):
                self.add("MEDIUM", "R8", ln, f"{ins} wraps the app in sh -c.",
                         'Call the binary directly, or make the script end with exec "$@".')

    def report(self, as_json=False):
        self.findings.sort(key=lambda f: (SEV_ORDER[f["severity"]], f["line"]))
        if as_json:
            return json.dumps(self.findings, indent=2)
        if not self.findings:
            return f"✅ {self.path}: no findings."
        counts = {s: sum(1 for f in self.findings if f["severity"] == s) for s in SEV_ORDER}
        out = [f"Audit of {self.path}  —  HIGH {counts['HIGH']} · MEDIUM {counts['MEDIUM']} · LOW {counts['LOW']}", ""]
        for f in self.findings:
            loc = f"line {f['line']}" if f["line"] else ".dockerignore"
            out.append(f"[{f['severity']:<6}] {f['rule']:<3} {loc:<14} {f['message']}")
            out.append(f"{'':>27}→ {f['fix']}")
        out.append("\nRules: see references/rules.md")
        return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dockerfile")
    p.add_argument("--context", help="build context dir (default: Dockerfile's dir)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if not os.path.isfile(a.dockerfile):
        print(f"not found: {a.dockerfile}", file=sys.stderr)
        sys.exit(2)
    ctx = a.context or os.path.dirname(os.path.abspath(a.dockerfile))
    audit = Audit(a.dockerfile, ctx).run()
    print(audit.report(a.json))
    sys.exit(1 if any(f["severity"] == "HIGH" for f in audit.findings) else 0)


if __name__ == "__main__":
    main()
