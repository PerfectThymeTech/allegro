# Research: A simulated caller that says nothing for a moment stays in the call

Read in the code, the issue and the specs 156 and 363 on 2026-12-31. The regression and the
design were tried on a copy outside the repository. There the regression fails with
`caller_failed`, as in the issue, and passes with the design. Nothing was run against the
real model.

## Where no words becomes wait

- **Decision**: in `check_words`, after the message is reduced to what can be spoken.
- **Rationale**: everything after the check then sees an ordinary `wait`. A message with
  only marks that are never spoken is as silent as an empty one.
- **Alternatives considered**: other instructions for the model (they lower the chance, but
  a model can still answer like this); handling it in `answer()` (a second place that knows
  what an answer means).

## Where to ask again

- **Decision**: one function in `services/judging.py`, around the request and its check.
- **Rationale**: whether an answer can be used is known only after the check, which differs
  for voice and text. `JudgeService` for text already lives there.
- **Alternatives considered**: in `FoundryJudge` (it doesn't check the answer, and the judges
  and **Make simulated caller** would change too, which is a non-goal); once in voice and
  once in text (the same rule in two places); a retry library (a new dependency for one
  repeat).

## The time

- **Decision**: one limit of 30 seconds around both requests (Q3).
- **Rationale**: Allegro asks after 30 seconds of silence, and the console waits at most 40
  seconds for a text message.
- **Alternatives considered**: 30 seconds for each request (rejected in Q3).

## A busy model in text conversations

- **Decision**: no second request in the runtime.
- **Rationale**: the console already waits and asks again. Both together would multiply the
  requests to a busy model.
- **Alternatives considered**: the same rule as in calls (more load without a benefit).

## The name of the field

- **Decision**: a new field `refusal`, and `reason_code` stays `failed`.
- **Rationale**: people and queries already use `failed`.
- **Alternatives considered**: the code as `reason_code` (existing queries would miss these
  calls).
