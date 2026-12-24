---
name: bug-hunt
description: Use when the user says "find bugs", "hunt bugs", "look for defects", "check for vulnerabilities", "review for bugs", "what could break", "scan for issues", or wants a defect-focused review (distinct from a general code-quality audit).
---

# Bug Hunt

Find real defects: things that break, corrupt data, leak resources, or can be exploited. Style, naming and "could be cleaner" are out of scope. A false positive costs someone a triage cycle and erodes trust in the rest, so fewer high-confidence findings beat many speculative ones.

## Scope

The files or directories the user names. Otherwise the changed files (`git diff --name-only HEAD`). If there are none, ask what to hunt.

## Hunt

Read every file in scope in full, and trace data from where it enters to where it is used. For each piece, ask what input, state, or sequence of events breaks it. Cover at least: logic flaws, concurrency and ordering, resource leaks, security at trust boundaries, swallowed or lost errors, and data integrity (nulls, coercion, missing transactions, time zones, pagination at scale).

A suspected bug is a finding only once you can state the trigger. If you can't construct one, demote it or drop it.

## Severity

- **Critical**: exploitable, loses or corrupts data, or crashes in production.
- **Warning**: a real bug under realistic conditions, with a bounded blast radius.
- **Suggestion**: a latent issue, an edge case, or hardening.

## Report

Open with one or two sentences on overall risk and the count per severity. Then each finding, grouped by severity, most severe first:

```
- [Category] file:line: what breaks. Trigger: the input or sequence that causes it. Fix: the concrete change.
```

Skip empty severities. End with the top three fixes in order.

Then offer to track the findings as GitHub issues through the `file-issues` skill, which owns the labels, template and confirmation step. Skip the offer when the user only wanted a read or the repo has no GitHub remote.
