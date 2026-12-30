# Research: A listening sound counts the same for Allegro and the caller

Read and run on 2026-12-30 with the code of `main` at `c5509773`. The trial was
discarded and isn't on this branch.

## Where the rule lives

- **Decision**: it stays in `services/turn_taking.py` as a public function with the side
  as a parameter, and `turn_waits.py` imports it.
- **Rationale**: it exists there once already, with its list and limits. Two more
  callers need no module of their own.
- **Alternatives considered**: a new module `listening.py` (moves code without a
  need, and makes the change larger); a copy in `turn_waits.py` (the issue rules it
  out); leaving the sounds out when a call is stored (the transcript would lose words,
  and stored calls wouldn't profit).

## Which time of the other side counts

- **Decision**: a sound is left out if it begins between the first and the last sound of
  one part of the other side, as in #588.
- **Rationale**: the rule stays the same for both sides, and Q1 needs no exception.
- **Alternatives considered**: only sounds that also end before the other side stops
  (option B of Q1, rejected by @marvinbuss); comparing with the other side's words after
  its own listening sounds are left out (the result would depend on the order, and two
  sounds at once could both stay or both go).

## Calls without stretches

- **Decision**: such a part counts as one stretch, and the rule leaves nothing out.
- **Rationale**: calls from before the turn-taking check have none, and `turn_waits`
  measures them today. FR-005 and SC-003 ask for no change there.
- **Alternatives considered**: no wait for such calls (changes the result of today);
  applying the rule to whole parts (the same, and a part can hold other pauses).

## Turn numbers

`turn_waits` compares the two sides within one stored turn. `voice_conversation.py`
raises the number only when the caller is asked for its next words, so a sound of Allegro
can't split one sentence of the caller into two turns. Grouping by turn stays.

## Trial

Results of the judge, slowest answer and response time. "Today" was measured in the
first session, "after" with this design. All 53 existing cases of the two test files
passed.

| Call | Today | After |
| --- | --- | --- |
| Allegro "Mm-hmm." 3.8 to 4.2 s, caller 2 to 6 s, answer at 7 s | Fail, both talked for 0.4 s; 1.0 s; no wait | Pass; 1.0 s; 1.0 s |
| "Mm-hmm. Friday." in one part, 3.3 to 3.7 s and from 4.5 s, caller 2 to 4 s | Fail; 0.5 s; no wait | Pass; 0.5 s; 0.5 s |
| Caller "Mm-hmm." 7 to 7.4 s, answer 4.5 to 12 s, Allegro again at 14.8 s | Pass; 0.5 s; 0.5 and 7.4 s | Pass; 0.5 s; 0.5 s |
| Allegro "Mm-hmm." 3.8 to 4.2 s, caller 2 to 4 s, answer at 9 s | Pass; 0 s; no wait | Fail, answer after 5.0 s; 5.0 s; 5.0 s |
| Allegro only "Okay." 3.8 to 4.2 s, caller 2 to 4 s and again at 9 s | Pass; 0 s; no wait | Fail, no answer for 5.0 s; 5.0 s; no wait |
| Allegro "Mm-hmm." at 4.5 s, after the caller stopped at 4 s | Pass; 0.5 s; 0.5 s | the same |
| Allegro "Yes." 3.8 to 4.2 s, caller 2 to 6 s | Fail, both talked for 0.4 s | the same |

## The runtime's time to the answer

- **Method**: the class `TurnTiming` of #612 at `3a4fcd3` ran with a set clock. The
  caller spoke from 2.0 to 4.0 s and Allegro said a sound from 3.8 to 4.2 s. The
  transcript came 0.1 s after the words, and the real answer at 9.0 s.
- **Finding**: the runtime knows remarks only by their place. A line before the
  delegation is a remark, so the wait goes on. Without a delegation the first line is
  the answer, also if it began before the caller stopped; that gives 0 s. If words begin
  after the line, the line answered the words before them, which is one more time of 0 s.
- **The same without Q1**: a "Mm-hmm" in the middle of the caller's sentence also gives
  an extra time of 0 s, next to the right one.
- **Result**: the table in the [plan](plan.md). The runtime gave 4.9 s where the table
  says 5 s, because of the assumed delay of the transcript.
- **Limit**: the times are made up. How often GPT-Live makes such sounds, and how its
  transcript splits the words, is unknown until the next 20 recorded calls.
