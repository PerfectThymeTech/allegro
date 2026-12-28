---
feature: 363-voice-callers
gate: analyze
round: 2
status: answered
---

# Implementation approval

**Answered on 2026-12-28: Q24: A, with six changes**, in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8158350941). The changes are
in the spec, plan, contract and tasks. They replace what the question says about #273, the reviews and
where the setting is on.

The analysis took five passes and found nothing left to fix. Answer in one pull request comment, for
example `@copilot Q24: A`. The answered first round (Q15 to Q17) is in
[`abceede`](https://github.com/PerfectThymeTech/allegro/blob/abceedeb08d6a9383e512401fcd8968a8e49293b/specs/363-voice-callers/questions.md).

## Q24: Implementation approval

**Question:** Do you approve the spec, plan and five tasks at b53137c for implementation, and defer two independent reviews to #273: the security review of the new path, its permit and Listen in, and the privacy review of the stored calls? Approving also accepts one risk: if the voice model sends its sound faster than real time, an interrupted part shows clearly more words than were heard, and an interruption at a number comes early. The times stay exact, and #273 measures this before anything is switched on. Approving also confirms these agent decisions:
Look: the panel of #156 with Listen in and the note "Only the transcript is kept", without the image's channel switch, microphone, message field and players (nobody can use them here);
Q4 and Q13: "Once, during amounts" interrupts at the first number in digits after the greeting, at the latest in the third answer, and "Often" in every second answer; if Allegro finishes first, it doesn't count (it can be counted in every language);
Q5: a part ends after one second of silence, and a part cut by the end isn't kept (nothing is stored after an ending);
Q6: being asked to wait uses no turn, and the caller decides again after 15 seconds of silence (agents announce lookups);
Q7: the runtime's end for silence shows as "Ended by Allegro" (Allegro says goodbye);
Q8: the caller gets the first voice that the live version doesn't use (the sides can be told apart);
Q9: the caller's last words are spoken and aren't a turn (as in #156);
Q10: End call also works from a second instance of the app, listening only where the call runs (two exist only during a deployment);
Q11: after a slow moment the call catches up by at most 100 ms, then goes on later (the times stay true);
Q12 and Q23: the first message and each turn can have 64 KiB (every saved caller and long answer fits);
Q14: the tasks name the lists of allowed log events and the README of the signed examples (new events are refused otherwise);
Q18: a goodbye that Allegro played to its end is kept (it would always be lost otherwise);
Q19: the app sends a sign of life every 3 seconds, and the caller's voice model hears silence (that side gets no sound);
Q20: when another agent goes on, a new part starts at the next pause of 0.3 seconds (each part names one agent);
Q21: the risk above is written into the plan and measured in #273 (our own measurements disagree);
Q22: the runtime picks the caller's voice, and its own goodbye names the Goodbye agent (no new message is needed).

Why it matters:

- **What you approve:** the [spec](https://github.com/PerfectThymeTech/allegro/blob/b53137c5ac86ad0157d00a4ee795dbff834fbbee/specs/363-voice-callers/spec.md), the [plan](https://github.com/PerfectThymeTech/allegro/blob/b53137c5ac86ad0157d00a4ee795dbff834fbbee/specs/363-voice-callers/plan.md) and the
  [tasks](https://github.com/PerfectThymeTech/allegro/blob/b53137c5ac86ad0157d00a4ee795dbff834fbbee/specs/363-voice-callers/tasks.md). Implementation starts once you approve.
- **The word risk is new since your answer to Q15.** "A few words off" holds while the voice model
  sends in real time. Our last measurement showed that, but older ones showed a long answer within
  seconds ([research](https://github.com/PerfectThymeTech/allegro/blob/b53137c5ac86ad0157d00a4ee795dbff834fbbee/specs/363-voice-callers/research.md)).
- **Until both reviews are recorded in #273,** nobody may set `CALLER_EVALUATION_STORAGE` in an
  environment. Without it no call can start.
- **Load and cost:** a call takes two of the runtime's five conversations for at most 10 minutes, and
  needs at most 200 short text requests. Only one call runs at a time.
- **If the work needs more than five tasks,** T001 to T003 come first (a call with transcript, times
  and end). Interruptions (T004) and Listen in (T005) are then named for a follow-up.

**Recommended:** Option A: the feature is off in every environment, stores nothing there and can be undone by reverting the pull request.

| Option | Description |
| --- | --- |
| A | Approve, accept the risk and defer both reviews to #273 |
| B | Request changes (describe them, or name a decision to overturn) |
| C | Both reviews first: implementation waits for independent reviewers |
