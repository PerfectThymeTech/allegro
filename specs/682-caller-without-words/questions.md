---
feature: 682-caller-without-words
gate: analyze
round: 2
status: answered
---

# Implementation approval

**Answered** by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/685#issuecomment-8256756366): Q6: A, approve, at `0bab7d84` with the agent decisions Q4 and Q5 and without a visual.

## Q6: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `0bab7d84` for implementation? Approving also confirms these agent decisions: each text request first checks that a conversation slot is free, because the documentation promises that people come first (Q4); the task for the second request also runs the tests of the judges, because it changes their service (Q5); there is no new visual and no diagram, because the pages stay as they are.

**Recommended:** A, approve. The change is small and stays in the runtime, and a trial on a copy outside the repository reproduced the error and passed with the change.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/0bab7d84c2bb8ae8734d676d1eb77b19cd92f3f2/specs/682-caller-without-words/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/0bab7d84c2bb8ae8734d676d1eb77b19cd92f3f2/specs/682-caller-without-words/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/0bab7d84c2bb8ae8734d676d1eb77b19cd92f3f2/specs/682-caller-without-words/tasks.md) at `0bab7d84`.

Why it matters: implementation starts as soon as you approve.

What is built:

1. One failing test for the empty words, then the fix: a caller that goes on without words waits.
2. One second request, in calls and in text conversations, with a short table of tests. Both
   requests together take at most 30 seconds. In a call, a busy model or one that can't be
   reached is asked again after one second.
3. The field `refusal` in the event `evaluation.caller_voice`, with one test. It holds only the
   fixed code, never text of the conversation.
4. The matching sentences in `docs/conversation-endpoints.md`.

Good to know:

- **The first commit fails on purpose.** It's pushed together with the fix.
- **A busy model in a text conversation** isn't asked again in the runtime, because the console
  already does this.
- **The cause of the call of 31 December isn't proven.** If it was another one, the second
  request can help there too, and the log then names the reason.
- **`Project checks`** is recorded as `pending` with the number of its run, as you asked. It must
  still be green before the merge.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: start implementation. |
| B | Request changes: describe them, or name the agent decision to overturn. |

Earlier round: Q1 to Q3 were answered in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/685#issuecomment-8256340504). The
questions are in [this version](https://github.com/PerfectThymeTech/allegro/blob/3f5c5e6bb46a109c4270b6c7288b33117e295d1d/specs/682-caller-without-words/questions.md).
