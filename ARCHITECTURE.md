# Architecture

A public Claude Code configuration: skills, agents, hooks and global instructions that are cloned or copied into `~/.claude`. There is no app, build or CI. The harness reads the files, and only the hooks, a few skill scripts and two workflow scripts run as code. Installation and the catalogue are in [README.md](README.md).

## Topology

```mermaid
flowchart LR
    harness["Claude Code harness"]
    subgraph config["~/.claude"]
        instructions["CLAUDE.md"]
        skills["skills/"]
        agents["agents/"]
        hooks["hooks/"]
    end
    github["GitHub"]
    t3["T3 Code orchestrator"]

    harness -->|"loads every session"| instructions
    harness -->|"loads when a request matches"| skills
    skills -->|"dispatch work to"| agents
    harness -->|"runs around tool calls, once wired in settings.json"| hooks
    skills -->|"PRs, reviews, issues"| github
    skills -->|"council seats, PR watching"| t3
```

- [`CLAUDE.md`](CLAUDE.md): personal global instructions. [`AGENTS.md`](AGENTS.md) is a symlink to it for other harnesses.
- [`skills/`](skills): one directory per skill, with its references and scripts beside `SKILL.md`.
- [`agents/`](agents): subagent definitions, including the review workers and the read-only auditor.
- [`hooks/`](hooks): two guards on Bash commands and a comment check on file writes. The wiring is in [README.md](README.md#hooks-hooks).

The delivery skills chain into each other: `full-send` runs `consult-council`, then `create-pull-request`, then `babysit-pr`. `full-stop` is the same chain without the merge.

## Main flow: code review

[`skills/code-review`](skills/code-review/SKILL.md) is the largest moving part. The skill only launches [`workflow.js`](skills/code-review/workflow.js), and each stage reads its instructions from `references/`.

```mermaid
sequenceDiagram
    participant S as "code-review skill"
    participant W as "workflow.js"
    participant R as "review-shell"
    participant F as "review-finder"
    participant P as "review-post"
    participant G as "GitHub"

    S->>W: "stage the script into .reviews/, launch with PR URL"
    W->>R: "triage"
    R->>G: "read PR facts"
    R-->>W: "facts"
    alt "skip rule matches"
        W-->>S: "skipped"
    else "tiny and safe"
        W->>R: "express check"
        R->>G: "approve"
    else "full review"
        W->>R: "set up worktree and filtered diff"
        W->>F: "find"
        F-->>W: "findings"
        W->>F: "refute"
        F-->>W: "verdicts"
        W->>R: "try to settle open questions"
        W->>P: "reconcile and compose"
        P->>G: "post one review"
    end
    W-->>S: "status line"
```

A root `REVIEW.md` in the reviewed repo changes the policy. See [`review-md.md`](skills/code-review/references/review-md.md).

## Boundaries and constraints

**Layout**

- Skills find each other by relative path (`../babysit-pr/...`) and agents by bare name. Renaming or moving one breaks its callers. The groups that must be installed together are listed in [README.md](README.md#installation).
- [`guard-pr-poll.sh`](hooks/guard-pr-poll.sh) tells the agent to run the waiter at `~/.claude/skills/babysit-pr/scripts/pr-wait.mts`. Moving the waiter breaks that advice.
- `CLAUDE.md` is what gets installed as global instructions, so what you add there applies to every project. The `harness-documentation` advice to delete `CLAUDE.md` in favour of `AGENTS.md` does not fit this repo.
- The repo is public. Personal, home-server and work-specific material stays out.

**Code review**

- Agents report facts and findings; `workflow.js` makes the decisions (skip, express, dedup, severity). This way a model misreading can cost an extra review but should not earn an approval.
- Finders never see the PR title or body, only claims extracted from it as assertions to test.
- If every finder fails, the run returns `failed:` and posts nothing.
- `review-shell` and `review-post` have narrow tool lists. `review-finder` has none, so it inherits every tool. Its description relies on a session-level disallow list to block editing, and this repo does not ship one.
- The express path approves from `review-shell`, so `review-post` is not the only agent that writes to GitHub.

**Hooks**

- All three fail open: when a hook can't tell what a command does, or `jq` or `python3` is missing, the call goes through. They are guard rails, not a security boundary.
- `check-comments.py` only warns. The two shell guards block with exit code 2.

## Key decisions

| Chosen | Rejected | Why |
|---|---|---|
| Flat `~/.claude` layout with bare names | Plugin namespaces, as in the private source repo | The repo is installed by cloning or copying into `~/.claude` ([#1](https://github.com/wezzcoetzee/claude-code-config/pull/1)). `workflow.js` still accepts `pluginName` for plugin installs. |
| Sync skills in from the private Fleet repo, adapted | | The public copy had fallen behind the versions in daily use ([#4](https://github.com/wezzcoetzee/claude-code-config/pull/4), as of 2026-12-24). |
| Leave the review eval harness out | Publishing it | It holds recorded private PR data ([#1](https://github.com/wezzcoetzee/claude-code-config/pull/1)). |
| Narrow tool lists on review agents | Every agent inheriting all tools | Much lower token cost, and the posting agent gets no tools for live systems (design notes in `workflow.js`). |
| Copy `workflow.js` into the working repo before launch | Running it in place | The Workflow tool refuses a script path inside the plugin cache. |
| A blocking hook against hand-written PR poll loops | Leaving it to instructions | Hand-rolled watchers read stale checks, missed comments and could spin forever ([`guard-pr-poll.sh`](hooks/guard-pr-poll.sh)). |
