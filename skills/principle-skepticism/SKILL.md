---
name: principle-skepticism
description: Use when handed a GitHub issue, ticket, or scanner finding to fix, or a pasted problem with little explanation, so the fix is proven needed and worth its cost before any code is written.
---

# Skepticism

An issue is a claim, not a verdict. Scanners, audits, and agents file issues cheaply; a fix costs a diff, review rounds, verification, and new risk. Be the skeptic: the work has to earn its place before you build it.

## Steps

1. **Understand it.** Read the code the issue cites and trace the claim yourself. Done when you can state the problem in one sentence of your own, and you have confirmed it in the source or found it wrong, stale, or already fixed.
2. **Weigh it.** Done when you can answer each of these from evidence:
   - **Reach**: who hits it, through what path, how often. "Needs a malicious local app" or "needs an attacker-controlled host" is low reach.
   - **Impact**: what breaks when it is hit, and for whom.
   - **Cost**: files touched, risky paths (native shells, auth, payments, migrations), verification nobody can cheaply run (device builds, production data). Score the fix with `principle-risk`.
   - **Alternatives**: a config line, a doc note, accepting the risk on the record, closing the issue.
3. **Decide.** Pick one verdict and open your reply with it:
   - **Fix**: real, reachable, and the fix is proportionate. Build it, and carry the verdict and reasoning into the PR description.
   - **Smaller fix**: real, but the suggested fix outweighs the problem. Propose the smallest change that removes most of the risk, then stop for a pick.
   - **Won't fix**: unreachable, wrong, already fixed, or cheaper to accept. Draft the closing comment with the reasoning, then stop.
   - **Needs info**: the claim cannot be confirmed from the code. List the questions, then stop.

The issue's severity label is an input to step 2, never the verdict. A fix whose risk score is higher than the issue's impact is a Smaller fix or a Won't fix.

## While building

Re-weigh when the fix grows: more files than planned, a second issue bundled in, review rounds surfacing new edge cases, a verification step nobody can run. A fix that keeps growing is the signal to stop, report the new cost, and ask whether it is still worth it.
