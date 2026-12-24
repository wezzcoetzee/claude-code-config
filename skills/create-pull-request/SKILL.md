---
name: create-pull-request
description: Use when the user asks to file, open or create a PR
model: sonnet
---

# Create Pull Request

Open a GitHub PR that follows the repo's conventions and that a reviewer can understand without the conversation behind it.

## 1. Gather context

Under T3 Code the linking tools are deferred. If `link_pull_request` is in the deferred tool list, load both once per session with a single `ToolSearch`, using the exact names from that list:

```
select:mcp__t3-code__link_pull_request,mcp__t3-code__list_thread_pull_requests
```

Commit any uncommitted work that belongs to the change, then rebase onto the latest base branch. Skip the rebase on a stack, or when other people have commits on the branch.

```bash
gh pr view --json url,state,isDraft 2>/dev/null
gh stack view --json 2>/dev/null
git fetch origin && git log --oneline origin/HEAD..HEAD
git diff origin/HEAD...HEAD
gh pr list --state all --limit 10
```

- **An open PR already exists for the branch:** update it instead of opening a duplicate, and tell the user.
- **`gh stack view` exits 0:** the branch is in a stack. Read [`references/stacked-prs.md`](references/stacked-prs.md) now, write one PR per layer that lacks one, and diff each layer against the layer below. Stop only if every layer has a PR.

The diff says what changed; the user's original request says why it mattered. The description needs both.

## 2. Update the docs

Fix whatever the diff made stale, in this PR: files the repo's own instructions name, READMEs, `CLAUDE.md`/`AGENTS.md`, `docs/`, ADRs, and generated files (run their build script). Grep the docs for names you renamed or removed. Don't scaffold missing docs or sweep unrelated ones. If a doc needs a decision that isn't yours, say so in the PR.

## 3. Write the body

Use the repo's PR template verbatim if it has one (`.github/`, the root or `docs/`, any casing, or a `PULL_REQUEST_TEMPLATE/` directory). Otherwise use [`assets/default_template.md`](assets/default_template.md).

- Open with the problem in plain words, then briefly how it is solved. Never lead with an inventory of what was deleted and renamed.
- Claim only what the diff or a run you saw supports. Leave a testing box unticked if you didn't see that test run.
- Link issues with one closing keyword each: `Closes #1` and `Closes #2` on separate lines. `Closes #1, #2` closes only the first. Check the branch name for an issue number.
- Close with a short line naming the model and harness.

> ❌ Removed implicit workspace carry-over from every "new thread" entry point. Deleted `buildContextualThreadOptions` and `startNewThreadInProjectFromContext`.
>
> ✅ Starting a new thread from an existing worktree silently ignored your "new worktree" default and reused the current one. Now new threads always use your configured defaults, and only inherit the project.

### Score the merge risk

Every PR gets this section, in the template's risk section if it has one, otherwise straight after the description. Keep the heading format so people and bots can find it:

```markdown
## Merge risk: Low (3/10)

Infrastructure only, no application code. The one change that can stop a running service, the consumer's secret prefix, fails the deploy rather than the pods if something is wrong. Rollback is a revert.

| Area | Risk | Why |
|---|---|---|
| Consumer secrets | Medium | Terraform runs before the ArgoCD sync, so a missing parameter fails the deploy and leaves the running pods alone. |
| WAF `URL_DECODE` | Low | Changes only how percent-encoded paths match, and legitimate clients don't encode path letters. |
```

The paragraph says what kind of change it is, what is most likely to go wrong and what happens then, and how it rolls back. Table rows are areas a reviewer would reason about separately, named by behaviour, riskiest first, each giving the mechanism. Drop the table when there is only one area.

Weigh blast radius, reversibility, whether a mistake fails loudly or silently, and whether you saw the risky path exercised. Say when it is unproven.

| Score | Band | Typical change |
|---|---|---|
| 1-2 | Low | Docs, copy, comments, tests, dev tooling |
| 3 | Low | Contained code change, tested, reverts cleanly |
| 4-6 | Medium | Shared code paths, config or infra, auth, a silent failure, thin proof, any breaking change |
| 7-8 | High | Schema or data migrations, customer messages or payments, permissions, hard to revert |
| 9-10 | High | Irreversible or production-wide: destructive migration, breaking public API, security boundary |

### Diagrams

Default to none. Add a Mermaid diagram only when it answers a question prose struggles with: a path across several components, a state machine, a fan-out, an architecture change where what moved is the point.

Quote every node and edge label (`A["pkg@1"]`, `A -->|"pkg@1"| B`). GitHub renders with Mermaid 11, where an unquoted `@` is a parse error. Validate against 11 before opening the PR, since 10 gives a false pass:

```bash
cd "$(mktemp -d)" && bun add mermaid@11 happy-dom >/dev/null 2>&1
# write the diagram body (no fences) to d.mmd, then parse it
bun -e 'import{Window}from"happy-dom";const w=new Window({url:"https://localhost"});Object.assign(globalThis,{window:w,document:w.document});const m=(await import("mermaid")).default;m.initialize({startOnLoad:false});await m.parse(await Bun.file("d.mmd").text());console.log("valid")'
```

If it doesn't print `valid`, fix the diagram or drop it.

## 4. Attach screenshots when the change is visible

Attach them only when all three gates pass:

1. **Visible.** The diff changes what someone sees in a browser or app UI, or the user asked for screenshots. Markdown, CLI output, emails, APIs, config and tests don't count.
2. **Supported.** `gh pr create --help | grep -q -- '--attach'` succeeds (gh 2.99+), and `gh repo view --json url --jq .url` is on `github.com` or `*.ghe.com`.
3. **Runnable.** The app starts locally on local or seeded data. Never capture from production, staging or a shared environment.

Then follow [`references/screenshots.md`](references/screenshots.md). If a gate fails or no image survives its checks, open the PR without them, delete the default template's screenshots section (in a repo's own template, write "No UI changes" when that is true), and tell the user which gate failed. Never hand-roll an upload through the API or a browser session.

## 5. Create the PR

Check the title, body and screenshots for secrets and private details first. On a stack, follow "Open the PRs" in [`references/stacked-prs.md`](references/stacked-prs.md) instead of the commands below; the rules on titles, drafts and linking still apply to every layer.

Match the repo's title convention, since the title usually becomes the squash commit. Name the outcome, not the mechanism: `perf(server): cut websocket frame size by 70% with compression`, not `perf(server): negotiate permessage-deflate on the websocket`.

```bash
git push -u origin HEAD    # --force-with-lease if the rebase rewrote pushed commits
gh pr create --title "<title>" --body-file /tmp/pr_body.md
```

Open a real PR, never a draft: review bots skip drafts. Add one `--attach <file>` per screenshot, using the same path the body references, then confirm `gh pr view <url> --json body --jq .body | grep -c /tmp/pr-shots` prints `0`.

If `gh pr create` fails, the PR may still exist, so never blindly rerun it:

- **stdout has a PR URL:** some uploads failed. Resend the whole body with every image: `gh pr edit <url> --body-file /tmp/pr_body.md --attach <file> ...`.
- **No URL:** check `gh pr list --head "$(git branch --show-current)" --json url` before retrying.
- **GraphQL rate limit used up:** REST has its own. Confirm no PR exists with `gh api "repos/<owner>/<repo>/pulls?head=<owner>:<branch>"`, then `gh api repos/<owner>/<repo>/pulls -f title=... -f head=<branch> -f base=<base> -F body=@/tmp/pr_body.md`. Add screenshots later with `gh pr edit`.

Under T3, call `link_pull_request` with the URL straight away and confirm it with `list_thread_pull_requests`. If linking fails, say so.

Give the user the PR URL. If they also asked you to watch it, continue with the `babysit-pr` skill.
