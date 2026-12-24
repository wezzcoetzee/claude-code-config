---
name: fix-up-pr
description: Use when the user says "fix up this PR", "get my PR green", "make the PR mergeable", or that CI is failing or conflicts block their PR, optionally merging it once green.
allowed-tools: Bash(gh pr view:*), Bash(gh pr checks:*), Bash(gh pr diff:*), Bash(gh pr ready:*), Bash(gh run view:*), Bash(gh run rerun:*), Bash(git status:*), Bash(git log:*), Bash(git diff:*), Bash(git fetch:*), Bash(git rebase:*), Bash(git merge:*), Bash(git add:*), Bash(git commit:*), Bash(git push), Bash(gh stack:*), Read, Edit, Write, Grep, Glob
argument-hint: "[pr]"
model: opus
---

# Fix Up a Pull Request

Get the PR into a mergeable, green state. Give the user a short plan, then work on your own, stopping only at the limits below.

## Limits

- Merge only when this request asks for it ("fix it up and merge it").
- Rebasing and `--force-with-lease` are fine on a branch only the user has committed to. Ask before rewriting history on a shared one.
- Stop and ask when a conflict or failure needs a product or design decision. Never guess at intent.

## 1. Establish state

In parallel: `gh pr view --json number,title,body,headRefName,baseRefName,isDraft,mergeable,mergeStateStatus,url`, `git status`, `git fetch origin`, and `git log origin/<branch> --format='%an' | sort -u` to see whether the branch is shared. With no PR, say so and stop.

**Stacked PR:** if `gh stack view --json 2>/dev/null` exits 0, sync, push and merge the way [`../create-pull-request/references/stacked-prs.md`](../create-pull-request/references/stacked-prs.md) says, and fix the lowest failing layer first.

## 2. Sync with the base branch

Use `baseRefName`, not an assumed `main`. Rebase, unless the branch is shared or the repo's history or CONTRIBUTING favours merge commits; then merge.

Resolve each conflict by what both sides were trying to do, using the log on each branch. Never take one side blindly or delete code to make it compile. Build and run the affected tests before you continue.

## 3. Get CI green

1. Wait with the `babysit-pr` waiter in the background, never your own poll loop. If `${CLAUDE_SKILL_DIR}` was not substituted, start from the "Base directory for this skill" path.
   ```bash
   node "${CLAUDE_SKILL_DIR}/../babysit-pr/scripts/pr-wait.mts" <pr> --checks-only
   ```
   Exit 0 is green, 1 lists `checks.failed`, 3 is a timeout, 4 is a `gh` error, 5 means the head moved or the PR closed, and 6 is a merge conflict (back to step 2).
2. Read the real failure with `gh run view <run-id> --log-failed`. Rerun a flake once (`gh run rerun --failed`); fix the root cause of anything else.
3. Reproduce the check locally before pushing, then wait again.

Done only when every required check passes on the latest commit.

## 4. Check the PR itself

- Title, description and linked issue still match the diff, and the repo's template is filled in.
- New logic that matters has a test. Add it, or list the gap when the intent is unclear.
- Name any branch protection rule still blocking the merge. If the PR is a draft, suggest `gh pr ready` and let the user decide.

## 5. Merge, only when asked

Requires green required checks, `mergeStateStatus` `CLEAN`, and no open test gap or decision. Otherwise report what is blocking. Never use `--admin`. Use the first method `gh repo view --json squashMergeAllowed,mergeCommitAllowed,rebaseMergeAllowed` allows, in the order squash, merge, rebase.

## Report

How it was synced, conflicts resolved, checks with evidence, whether it merged, and anything still needing the user.
