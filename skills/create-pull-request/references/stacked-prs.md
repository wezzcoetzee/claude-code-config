# Stacked PRs

A stack is an ordered chain of branches managed by [`gh stack`](https://github.com/github/gh-stack). Each branch gets one PR based on the branch below it, so a reviewer sees only that layer's diff. The bottom layer is based on trunk (usually `main`) and merges first.

Every git skill that pushes, syncs or merges reads this file when the branch is in a stack. The rules here replace the plain `git push`, `git rebase` and `gh pr merge` steps in those skills.

## Detect a stack

```bash
gh stack view --json 2>/dev/null
```

Exit 0 means the current branch is in a stack. Any other exit, including `gh stack` not being installed, means it isn't: carry on with the ordinary single-PR flow. Never install the extension or start a stack the user didn't ask for.

The JSON lists the layers bottom to top:

```
trunk, currentBranch
branches[]      name, isCurrent, isMerged, isQueued, needsRebase
branches[].pr   number, url, state; absent when the layer has no PR yet
```

Parse stdout only. Status messages go to stderr, so branch on the exit code instead.

## Never block on a prompt

`gh stack` opens a prompt or a full-screen TUI whenever it thinks it has a terminal, and an agent waits on it forever. Always use the flagged form:

| Run | Never run |
|---|---|
| `gh stack view --json` | `gh stack view` |
| `gh stack submit --auto --open` | `gh stack submit` |
| `gh stack add <branch>` | `gh stack add` |
| `gh stack checkout <target>` | `gh stack checkout`, `gh stack switch` |
| | `gh stack modify` (TUI only) |

If the repo has more than one remote, pass `--remote <name>` to `push`, `submit`, `sync` and `rebase`.

## Open the PRs

`gh stack submit` replaces `git push` + `gh pr create`. It pushes every layer, opens a PR for each layer that lacks one, sets every PR's base to the layer below and links them as a Stack on GitHub.

```bash
gh stack submit --auto --open
```

`--open` matters: without it the PRs are drafts, and review bots skip drafts.

`--auto` gives every PR a generated title and body, and never touches a PR that already exists. So write each new layer's title and body with the normal create-pull-request steps, from that layer's own diff (`git diff <layer below>...<layer>`), then apply them:

```bash
gh pr edit <number> --title "<title>" --body-file /tmp/pr_body_<number>.md
```

Each body describes its own layer. Add a line pointing at the layer below ("Builds on #41") so a reviewer who lands mid-stack knows where to start. Don't repeat the whole stack's story in every PR.

Under T3, link every layer's PR, not just the one you're on (`link_pull_requests` takes them all at once).

## Change a lower layer

A fix for something a lower layer owns goes on that layer, not on top:

```bash
gh stack checkout <layer>       # or gh stack down
# edit, git add, git commit
gh stack rebase --upstack       # replay every layer above onto the fix
gh stack push
gh stack checkout <where you were>
```

`gh stack push` force-pushes with a lease, every layer at once. That is the stack's normal way of working, not the history rewrite the other skills ask you to confirm. Still confirm first if anyone else has commits on a layer.

## Sync with trunk

`gh stack sync` replaces fetch + rebase + push. It also handles a lower layer that was squash-merged, which a plain rebase gets wrong.

```bash
gh stack sync
```

If the local and remote stacks have diverged, `sync` prints both, changes nothing and still exits 0 with `Sync aborted` in its output. Report that to the user. Don't pick a side.

On a conflict, `sync` exits 3 and puts every branch back how it was. Run `gh stack rebase` to bring the conflict back, resolve it, `git add`, then `gh stack rebase --continue` (or `--abort`). Then `gh stack push`.

## Merge

Merge only when the user asked for this stack to be merged. Never infer it from "it's green" or from a skill's default.

```bash
gh stack merge <pr-number> --yes --squash   # that PR and every unmerged PR below it
```

`gh pr merge` cannot merge a stacked PR. Pass `--yes` only because the user already said to merge. It skips the confirmation the user would otherwise see. Use the repo's allowed merge method.

If trunk uses a merge queue, `gh stack merge` queues the PRs instead of merging them. gh-stack has open bugs there (layers left open, wrong bases), so after queueing, re-read `gh stack view --json` and report any layer that didn't land rather than retrying.

## Exit codes worth knowing

| Exit | Meaning | Do |
|---|---|---|
| 2 | Not in a stack | Use the single-PR flow |
| 3 | Rebase conflict | Resolve, then `gh stack rebase --continue` |
| 7 | Rebase already in progress | `gh stack rebase --continue` or `--abort` |
| 8 | Stack file locked | Another `gh stack` is running. Retry once after a few seconds |
| 9 | Stacked PRs not enabled on this repo | Tell the user and fall back to the single-PR flow |
