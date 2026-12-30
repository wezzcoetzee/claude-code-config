---
name: harness-documentation
description: Use when the user asks to set up, update, regenerate or audit project or architecture docs, or to add architecture or flow diagrams.
model: opus
---

# Harness documentation

Write project docs an agent can work from without reading the whole codebase. Every doc costs context and goes stale, so a file exists only when it says something the code can't.

## Which files

Follow the layout the repo already has. In a repo with none, start with the first two and add others only when there is real content for them:

| File | Holds |
|---|---|
| `AGENTS.md` | Commands, conventions, constraints and traps an agent needs on every task |
| `ARCHITECTURE.md` | What the system does, its parts and boundaries, data flow, external services |
| `docs/adr/` | One decision per file, through the `create-adr` skill |
| `docs/<topic>.md` | Depth one area needs: security, reliability, the data model |

`AGENTS.md` is canonical. When a repo has both it and `CLAUDE.md`, move anything unique out of `CLAUDE.md`, then delete it. Don't leave a pointer behind: Claude Code (2.1.277 and later) reads `AGENTS.md` natively, but only when there is no `CLAUDE.md`, and a markdown link doesn't import the file.

## Writing

- Derive everything from the code: real services, paths and commands. Ask about gaps rather than guessing, and leave no placeholders.
- Update existing docs section by section and keep what the user wrote.
- Open with what the thing is and why it exists. State constraints directly, and give the reason behind a choice so nobody re-proposes the rejected option.
- Link instead of repeating. Date anything volatile.
- Use a Mermaid diagram for topology, a multi-step flow, a state machine or a data model, one question per diagram, with labelled edges and quoted node labels. Update it with the code it describes.
- Mark generated docs at the top with the command that regenerates them.

## Audit

When asked to audit, change nothing. Report a checklist, worst first: content that contradicts the code, dead paths, commands and links, missing docs that would have prevented a wrong decision, and files not worth keeping.
