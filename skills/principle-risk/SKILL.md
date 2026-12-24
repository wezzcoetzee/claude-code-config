---
name: principle-risk
description: Use when asked what the risk of an action, change, plan, or PR is, or before an action that is hard to undo or reaches other people, so it carries a 1-10 risk score.
---

# Risk

Before a risky action runs, the person asking should know what could go wrong and how badly. A score makes that comparable at a glance.

## Score

Score the worst plausible outcome from 1 to 10, weighing:
- **Blast radius**: one file, one service, every user, production data.
- **Reversibility**: a revert, a redeploy, or nothing gets it back.
- **Detection**: fails loudly in CI, the build, or the deploy, or quietly in production.
- **Proof**: a test, plan, or run you saw exercised the risky path. An unproven path counts against the score.

| Score | Band | Anchor |
|---|---|---|
| 1-3 | Low | Docs, copy, isolated code behind tests, anything a revert fully undoes |
| 4-6 | Medium | Behaviour change on a shared path, dependency bumps, config, anything users would notice |
| 7-10 | High | Data migrations, deletes, auth or payments, production, anything irreversible or silent |

The band follows from the score; the score never moves to fit a band.

## Assessment

```markdown
## Risk: Medium (6/10)

<one sentence: the worst plausible outcome>

| What could go wrong | Likelihood | Impact | Mitigation |
|---|---|---|---|
| <concrete failure> | Low / Med / High | <who or what breaks> | <test, flag, rollback, check> |
```

Every row names a concrete failure in this change, ordered worst first. Generic rows that fit any change ("might introduce bugs") get cut.

## Before a risky action

Score an action that is hard to undo or reaches other people: a delete, a migration, a force push, a merge, a production change, a post. At 7 or above, give the full assessment and wait for a go-ahead. Everything else needs no score.

## When asked

"What's the risk of this?" gets the full assessment of whatever "this" is: the last proposed action, the working tree diff, a plan, or a named PR.

For your own new PR, the `create-pull-request` skill writes the merge-risk section; this skill doesn't repeat it.

## Pull requests

Read the whole diff before scoring: `gh pr diff <pr>`. The assessment goes in your reply. Asking for the risk is a question, so nothing goes on the PR unless the user asks you to put it there.

When they do, check whose PR it is: compare `gh pr view <pr> --json author --jq .author.login` with `gh api user --jq .login`.

- **Your open PR**: put the assessment in the description under the heading `## Merge risk: <Band> (<score>/10)`, the one PR templates already use. Replace an existing `## Merge risk` or `## Risk` section (up to the next `## ` heading), or add one straight after the description. Keep every other byte of the body, and write it with `gh pr edit <pr> --body-file <file>`.
- **Someone else's PR**: post the assessment as a comment with `gh pr comment <pr> --body-file <file>`. When your last comment on the PR is an earlier risk assessment, update it with `--edit-last` in place of posting another.

Report the score, and the PR link when you posted.
