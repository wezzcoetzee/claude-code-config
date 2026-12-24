---
name: create-adr
description: Use when asked to write an ADR, record or document an architecture decision, or supersede an ADR.
argument-hint: "[topic-or-input]"
---

# Create ADR

Interview the user about one decision, then write a record of a page or less into `docs/adr/`.

## 1. Gather context

The argument seeds the interview; it never replaces it.

- A Confluence URL or Jira key: fetch it with the Atlassian MCP tools. If they aren't available, ask the user to paste the text.
- A path to a `.md` file: read it.
- Anything else is the topic. With nothing, ask which decision to record.

Read the related code and existing ADRs before asking anything they already answer.

## 2. Interview

Ask **one question per turn, then stop and wait**. Add your recommendation as a proposal; it isn't decided until the user answers. Follow up on the vaguest or riskiest part of each answer, especially alternatives dismissed quickly and downsides glossed over. Cover, in order:

1. **Context**: what forces the decision now, the hard constraints, and what a reader needs in a year. Is it being made now, or did the code already make it?
2. **Decision**: "We will ..." in one sentence, and who the deciders are.
3. **Why not**: every alternative genuinely considered, including doing nothing, and why it lost. This is most of an ADR's long-term value. No strawmen.
4. **Consequences**: what gets easier, what gets harder, what we now have to live with.

A section is done when no further question would change the ADR. Before drafting, ask whether there is anything to add or correct, and wait for the answer. Never invent a constraint, alternative or consequence. A second decision that surfaces gets its own ADR.

## 3. Write

- **Path:** `docs/adr/<NNNN>-<title-kebab-case>.md`, numbered one above the highest existing ADR, starting at `0001`. Never skip or reuse a number. If the repo keeps ADRs elsewhere, use its location and numbering, and tell the user the standard is `docs/adr/`.
- **Format:** [`template.md`](template.md) exactly, with the same headings, order and frontmatter.
- **`status`:** `proposed` by default, `accepted` when the user confirms it is decided, `as-built` when recovering a decision the code already made.
- **`date`:** the day the decision was made. For `as-built`, the date of the commit that introduced the behaviour, which Context cites.
- **`deciders`:** always ask; default to `git config user.name`.
- **Title:** a short imperative phrase, with no number.

Show the user the path and the rendered ADR.

## Superseding

ADRs are immutable, so a changed decision is a new ADR that links the old one under **Related**. In the old one, make only two edits: `status: superseded`, and "Superseded by [NNNN: <title>](NNNN-<title>.md)." as the first line of the body. Show the user both.
