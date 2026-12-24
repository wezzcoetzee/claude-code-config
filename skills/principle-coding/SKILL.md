---
name: principle-coding
description: Use when writing, editing or refactoring any code, however small, so it stays simple, typesafe and free of noise comments.
user-invocable: false
---

# Coding

- Always follow KISS, YAGNI and DRY. Build what is needed now, in the simplest shape that works.
- Split files that mix concerns. Keep endpoints thin, with business logic in testable services.
- TypeScript: infer types and let them flow from the source, so a change doesn't ripple everywhere. No `any`, `@ts-ignore`, empty catch blocks, or one-line functions that only wrap a cast.
- Keep the docs your change touches accurate.

## Comments

Agents write this code and agents read it. They read the code itself, so a comment that repeats what the code says is noise: it costs tokens and goes stale.

Default to no comment. Keep one only when the code cannot carry the information:
- a non-obvious invariant or constraint
- a workaround and the reason for it
- a public API contract

When you edit a file, delete every comment in it that fails the test above. Common ones:
- restates the line, the variable, or the function name
- section banners and dividers
- commented-out code
- history: "added for X", "changed from Y", "new"

If your change made a comment wrong and it still passes the test, fix it. Otherwise delete it.

Do not open files only to delete comments.
