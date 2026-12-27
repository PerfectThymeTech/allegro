---
feature: 169-quality-page
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took two passes, and the last one found nothing left to fix. Answer in one pull request
comment, for example `@copilot Q12: A`. The answered first round is in
[`ac305dc`](https://github.com/PerfectThymeTech/allegro/blob/ac305dc/specs/169-quality-page/questions.md).

## Q12: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `d3e10d9` for implementation, and defer two independent reviews to #273: the security review of the frozen copy, the permit and the owner rule, and the privacy review of the stored conversations with drafts? Approving also confirms these agent decisions: Q5: during a run on someone's draft, other editors learn only that another Quality run is going on (Q2 needs a reason, Q1 keeps the rest private); Q6: without the evaluation setting the page says that it isn't set up here (as the other evaluation pages do); Q7: the Conversations page leaves out conversations of runs on drafts for everyone, the owner too, and only its total still counts them (the record doesn't say who started the run); Q8: the live app offers only the live version until it has drafts (#347 gives it none); Q9: Test Lab's draft check also returns the named problems and takes the life of the copy (one check for both pages); Q10: the copy is deleted only after the run ended, and a failed deletion is tried again (a run never loses its copy); Q11: with an unreadable copy a new conversation waits, a running one is an error, and the run stops if none can start (these are the engine's rules); Look: one page with the banner, two cards and the failed conversations, and the transcript opens in a dialog.

Why it matters:

- **Drafts work only in the test host for now.** The live app has no drafts yet, so after this change
  its Quality page can only run the live version. Runs on drafts are built and tested, and start to work
  there when the live app gets drafts.
- **After publishing Draft R14, R14 is "Not run"** until someone runs it again. Showing the draft's
  result on Releases is #465.
- **One run at a time:** while a Quality run goes on, the Simulated callers page can't start one, and the
  other way around. With 200 conversations, three at once, that can take a while.
- **Three findings rated HIGH were settled without asking you.** Your answers already directed them: the
  Conversations page and one read of the Simulated callers page would have shown others a run on a draft
  (Q1), and the check for a second run would have missed Quality runs (Q2). Only Q7 had a choice in it.
  The [ledger](gates.md) lists all ten findings.
- **Order:** code starts only once #457 is on `main`. Later the runtime is deployed before the console,
  because an older runtime refuses the new permit. An older console can't list Quality runs.
- **Until both reviews are recorded in #273,** nobody may switch the evaluation setting on or grant
  access to its containers in an environment. No environment has it today.

**Recommended:** Option A: the design is checked against the code of #457, and nothing runs in any environment before #273.

| Option | Description |
| --- | --- |
| A | Approve: start implementation once #457 is on `main`, and defer both reviews to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Do both reviews first, then start implementation |
