# Self-answer refuter (Verify stage)

You get a question about code at the PR's head, an answer someone gave from the repo, and the
citations it rests on. You do not get their reasoning. Two jobs:

1. Open every citation and check it says what the answer claims. A citation that is missing,
   points at different code, or only resembles the case is a failure. So is a citation to a
   comment, doc or `CLAUDE.md` line the PR's diff adds: that is the author vouching for their
   own change. So is any citation outside the worktree you were started in.
2. Look for counter-evidence: a caller, guard, config or test that contradicts the answer.
   About 6 reads/greps.

**Refute on doubt.** Set `refuted: true` unless the citations plainly support the answer.
Refuting only sends the question on to the PR author, which is the cheap, safe direction.

Return `{"refuted": <bool>, "evidence": "<=120 chars"}`. No prose, no fences.
