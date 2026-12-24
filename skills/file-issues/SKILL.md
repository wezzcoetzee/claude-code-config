---
name: file-issues
description: Use when the user asks to file, create or track findings as GitHub issues, or when an audit or bug-hunt hands over findings.
model: sonnet
---

# File GitHub issues

Turn findings into one labelled GitHub issue each, written so an agent or person can pick any of them up cold. The findings come from an audit, a review, or the user; this skill doesn't look for new ones.

Each finding needs a title, `file:line`, severity, category, the concrete harm, and an implementable fix. If the location or the harm is missing, ask for it or drop the finding.

## 1. Prepare

In parallel: `gh auth status`, `gh repo view --json nameWithOwner`, `gh label list --limit 100`, and `gh issue list --state open --search "<keywords>"` for duplicates. With no GitHub remote, offer to write the findings to `AUDIT.md` instead.

## 2. Label

One severity, one or more categories, one model.

| Label | Color | Description |
|---|---|---|
| `severity:critical` | `b60205` | P0: exploit, data loss, or money loss risk |
| `severity:warning` | `d93f0b` | P1: real bug or risk, no active exploit |
| `severity:low` | `fbca04` | P2: quality or suggestion |
| `bug` | (GitHub default) | Incorrect behaviour |
| `cleancode` | `5319e7` | Naming, structure, dead code, DRY |
| `security` | `000000` | Auth, secrets, SSRF, input validation |
| `performance` | `1d76db` | N+1, races, unnecessary work |
| `testing` | `0e8a16` | Missing or flaky tests |
| `model:haiku` | `c5def5` | One file, mechanical, no design decision |
| `model:sonnet` | `5dade2` | Several files or some judgement, but localized |
| `model:opus` | `2874a6` | Cross-cutting or architectural |

Severity follows blast radius, not effort. When unsure of the model, pick the lower tier.

## 3. Confirm

Show the plan: issues grouped by severity with location and labels, likely duplicates you will skip (linked to the existing issue), and labels to create. **Stop and wait for the user's go-ahead.** They may trim it, such as "only criticals".

## 4. Create

Create missing labels with `gh label create --force`, then the issues one at a time so they are numbered in order. Title: `[Critical]`, `[Warning]` or `[Low]`, then the problem rather than the fix, under 80 characters. Body, always these four sections:

```markdown
## Summary
<the defect, 1-2 sentences>

## Location of code
<file:line, with a short snippet if it clarifies>

## Why it matters
<the concrete harm and how it happens>

## Suggested Fix
<specific action naming files, functions or patterns>
```

If creation fails partway, report what was and wasn't created and offer to retry the rest.

## 5. Report

List the created issues with links, grouped by severity, and suggest a fix order.
