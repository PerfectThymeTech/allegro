---
feature: 675-pause-after-first-sentence
gate: implement
round: 4
status: answered
---

# The outcome that this pull request can prove: answered

@marvinbuss chose A in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/678#issuecomment-8257232302), which also
approves the design with this one sentence changed, if the check of the sentence finds nothing new.

The three tasks are done and pushed. The merge check still can't pass, and the reason is a sentence
that I wrote into the spec, not the code.

## Q9: Expected outcome

**Question:** May the expected outcome in the spec name what the automated test proves, instead of the result of the recorded run?

Why it matters: the check accepts a repair only if the passing test shows exactly the expected
outcome of the spec. That sentence is about the recorded run (90 % of the pauses at most 0.6 seconds).
The run follows the merge and the deployment, so nobody can show it before. I didn't record it as
seen, because it wasn't measured.

| Option | Description |
| --- | --- |
| A | Change the sentence as below. The recorded run stays a success criterion (SC-002, SC-003) with the rule from Q3 |
| B | Keep the sentence. The pull request then stays a draft, because the run it needs comes only after the merge |

New sentence: "In an automated call with a finished answer and a late or missing confirmation of the
first sentence, the voice gets the rest within one second of its first word, once and in order."

**Recommended:** Option A: the test proves this sentence today, and your recorded run still decides whether the pause is short enough.

After A, I change only this sentence in the spec, repeat the checks of the design and ask you for the
approval again, because each change of the spec needs one. The code stays as it is.

Q1 to Q3 are answered in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/678#issuecomment-8255425447), and Q8 with
the agent decisions Q4 to Q7 in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/678#issuecomment-8256131622).
