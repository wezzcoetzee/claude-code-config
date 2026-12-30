# Claude Code Config

My personal Claude Code configuration - mostly not created by me, but sourced from many talented people in the community.

## Installation

### Option 1: Git Clone

Git only clones into a `~/.claude` that is missing or empty. If you already have one, use Option 2.

```bash
git clone https://github.com/wezzcoetzee/claude-code-config.git ~/.claude
```

### Option 2: Selective Install

```bash
# Clone elsewhere first
git clone https://github.com/wezzcoetzee/claude-code-config.git /tmp/claude-config

# Copy what you need
mkdir -p ~/.claude/{skills,agents,hooks}
cp -r /tmp/claude-config/skills/* ~/.claude/skills/
cp -r /tmp/claude-config/agents/* ~/.claude/agents/
cp -r /tmp/claude-config/hooks/* ~/.claude/hooks/
```

Some skills lean on each other or on agents: `code-review` needs the three `review-*` agents and Claude Code's Workflow tool, `cleanup` and `greenfield` fan out `code-auditor`, `full-send` chains `consult-council`, `create-pull-request` and `babysit-pr`, `fix-up-pr` and the `guard-pr-poll.sh` hook use the `babysit-pr` waiter, `principle-skepticism` scores with `principle-risk`, and `principle-html-communication` defers to `principle-ui`. The git skills share `create-pull-request/references/stacked-prs.md`. Copy those together.

## Contents

### Skills (`skills/`)

Claude applies these automatically, except `cleanup`, which you run as `/cleanup`.

| Skill | Description |
|-------|-------------|
| `address-pr-comments` | Work through PR review threads: fix, explain, or ask |
| `app-store-screenshots` | Capture simulator/app screenshots and composite them into framed App Store marketing images |
| `babysit-pr` | Monitor a PR through review and CI, acting on real findings only |
| `bug-hunt` | Defect-focused review for logic flaws, races, leaks, vulnerabilities |
| `cleanup` | Remove dead code and redundant tests, then open a PR with before/after stats |
| `code-review` | Multi-agent PR review workflow (triage, find, skeptic verify, post) that posts to GitHub |
| `consult-council` | Three reviewers from three labs review a PR until they agree (needs T3 Code's orchestrator with Codex and Grok) |
| `create-adr` | Write or supersede an Architecture Decision Record |
| `create-pull-request` | File a concise pull request from the actual diff |
| `demo-video` | Film a feature in your own web app as a Motion animation, for a team demo or promo |
| `docker-image` | Make a Docker image small, fast to rebuild, non-root and cleanly stoppable, with an audit script |
| `file-issues` | Turn audit findings into labelled, templated GitHub issues |
| `fix-up-pr` | Rebase, resolve conflicts and get CI green, merging only when asked |
| `full-send` / `full-stop` | Finish work unattended through to a merged (or merge-ready) PR |
| `greenfield` | Audit a whole system as if rebuilding it from scratch and report what you would change |
| `harness-documentation` | Generate AI-friendly project architecture documentation with Mermaid diagrams |
| `principle-coding` | Keep code simple and typesafe, and only comment where the code cannot explain itself |
| `principle-html-communication` | Publish plans, reports, and UI mocks as hosted HTML instead of markdown |
| `principle-risk` | Give a risky action or PR a 1-10 risk score |
| `principle-skepticism` | Prove an issue is real and worth its cost before fixing it |
| `principle-tests` | Every test guards logic that matters; none keeps dead code alive |
| `principle-ui` | UI and mocks come out colorful, vibrant, and creative |
| `workflow-subagents-implementation` | Run a plan or staged task list as a fanned-out subagent workflow |
| `worktree-cleanup` | Inventory and prune worktrees left behind by agent runs |

### Agents (`agents/`)

Custom subagents for specialized tasks.

| Agent | Description |
|-------|-------------|
| `bug-buster` | Test-driven bug fixing with reproduction tests |
| `clean-code-engineer` | Implement features or refactor with strict clean code principles |
| `code-auditor` | Read-only auditor that applies a rubric to one slice of a codebase |
| `open-source-librarian` | Research OSS with citations |
| `review-finder` / `review-shell` / `review-post` | Workers for the `code-review` workflow |

### Hooks (`hooks/`)

| Hook | Event | What it does |
|------|-------|--------------|
| `guard-default-branch.sh` | PreToolUse `Bash` | Blocks commits and pushes on the default branch, and force pushes without `--force-with-lease` |
| `guard-pr-poll.sh` | PreToolUse `Bash` | Blocks hand-written GitHub poll loops and sleeps over 30s, and points to the `babysit-pr` waiter |
| `check-comments.py` | PostToolUse `Write\|Edit` | Warns when an edit is mostly comments that restate the code |

Hooks need wiring up in `~/.claude/settings.json`. All three fail open if `jq`/`python3` is missing.

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Bash", "hooks": [
        { "type": "command", "command": "~/.claude/hooks/guard-default-branch.sh" },
        { "type": "command", "command": "~/.claude/hooks/guard-pr-poll.sh" }
      ] }
    ],
    "PostToolUse": [
      { "matcher": "Write|Edit|MultiEdit", "hooks": [{ "type": "command", "command": "python3 ~/.claude/hooks/check-comments.py" }] }
    ]
  }
}
```

### Instructions

- `CLAUDE.md` - personal global instructions loaded into every Claude Code session.
- `AGENTS.md` - a symlink to `CLAUDE.md`, for harnesses that read `AGENTS.md` (e.g. Codex).

## Recommended Third-Party Skills

Not checked into this repo. Installed via `npx skills add` - browse more at [skills.sh](https://skills.sh).

```bash
npx skills add https://github.com/vercel-labs/skills --skill find-skills
npx skills add https://github.com/coreyhaines31/marketingskills --skill seo-audit # There are more great skills in this library
npx skills add https://github.com/coreyhaines31/marketingskills --skill ai-seo
npx skills add https://github.com/anthropics/skills --skill frontend-design
npx skills add https://github.com/Bil0000/Hill-Climb --skill hill-climb
npx skills add https://github.com/pbakaus/impeccable # Also installs its companion skills (polish, critique, layout, ...)
npx skills add https://github.com/shadcn/ui --skill shadcn
```

## Recommended Plugins

Plugins I use alongside this config. Install via CLI:

### Official Plugins

```bash
claude plugin install context7     # Up-to-date library docs over MCP
claude plugin install skill-creator
claude plugin install swift-lsp    # Swift language server, for iOS/macOS work
```
