---
feature: 492-caller-background-noise
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took two passes and found nothing left to fix. Answer in one pull request comment, for
example `@copilot Q5: A`. The answered first round (Q1 to Q3) is in
[`19b7c74`](https://github.com/PerfectThymeTech/allegro/blob/19b7c7428c916db7905a21fa94b74415166b4105/specs/492-caller-background-noise/questions.md).

## Q5: Implementation approval

**Question:** Do you approve the spec, plan and two tasks at 19b7c74 for implementation? One number in the plan is an assumption: "normal speech" is set to 26 dB below the loudest possible sound, because the caller's real voice couldn't be measured here. If that is wrong, the noise is louder or quieter against the voice than 20 and 10 dB, until the number is changed after the first call in `int`. Approving also confirms this agent decision: Q4: the checks also run the existing runtime test that only written words of the caller restart the clock for silence (the stand-in for Allegro can't prove that).

Why it matters:

- **What you approve:** the [spec](https://github.com/PerfectThymeTech/allegro/blob/19b7c7428c916db7905a21fa94b74415166b4105/specs/492-caller-background-noise/spec.md), the
  [plan](https://github.com/PerfectThymeTech/allegro/blob/19b7c7428c916db7905a21fa94b74415166b4105/specs/492-caller-background-noise/plan.md) and the
  [tasks](https://github.com/PerfectThymeTech/allegro/blob/19b7c7428c916db7905a21fa94b74415166b4105/specs/492-caller-background-noise/tasks.md). Implementation starts once you approve.
- **When both sides are silent, nothing changes.** The runtime doesn't count sound as activity, only
  words that the voice model wrote down. If the model writes words that nobody said, the call ends at
  the caller's limits of minutes and turns.
- **Times and turns** come from the caller's voice before the noise is mixed in. If Allegro itself
  takes noise for speech and stops or answers, the times show that, because it really happened.
- **The form gets one line** below Background: "Only these add a sound to a voice call: Train, light
  noise; Street; Busy office."
- **Nobody has listened to the sounds yet.** Three files of 384 KB each come into the repository, made
  by one script.

**Recommended:** Option A: the change is small, touches no file of runs, and going back to the image from before makes every call quiet again.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name Q4 to overturn it) |

**Answer:** A, approved for the spec, plan and tasks at 19b7c74, including Q4, in [comment 8167990791](https://github.com/PerfectThymeTech/allegro/pull/516#issuecomment-8167990791).
It doesn't cover merging. Decided by Copilot under the standing instruction and posted from the account
of marvinbuss, not a personal decision of his.
