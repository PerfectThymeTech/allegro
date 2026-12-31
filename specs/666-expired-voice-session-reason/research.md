# Research: An expired voice session always says that it expired

Tried on 2026-12-31 on a copy of the runtime. The voice model, the agents' model and the clock are
synthetic, as in the existing tests.

## What the trial showed

| Forced to notice the expiry first | Today | With the design |
| --- | --- | --- |
| Voice relay, Test page: reading an event, sending sound | 4502 | 4401 in 8 of 8 runs each |
| Voice relay, caller voice: reading an event, sending sound, sending words | 4502; words 4500 or 4401 | 4401 in 8 of 8 runs each |
| Voice relay, Test page, with a `ping` | 4403 or 4502 | 4401 in 10 of 10 runs |
| Work on a request, each of its three checks | 4502 | 4401 at each check |
| Any of the first 30 checks after a request | not tried | 4401 in 30 of 30 |
| Call to a customer system | The reason is lost in the work | The work passes the reason on |

**Found in analyze.** A call to a customer system can still be running when the session expires. Its
deadline is then the end of the session, so the real `capability_client.py` reports a timeout, not
an expiry (tried with the real client). When such a timeout reached the work, the Test page closed
with 4502 in 4 of 4 runs, both today and with the design. Checking right there whether the session
has expired gave 4401 in 4 of 4 runs, and left a call that failed before the expiry and a lost
authority as they are today (4 of 4 runs each).

**Limits.** The call to a customer system was tried on the work itself, not through the endpoint,
and with a stand-in for `capability_client.py`. That this file also replaces the reason was only
read in the code. T003 tests both.

## Where to keep the reason

- **Decision**: at the three places that replace it, for the one code `session_expired`.
- **Rationale**: the maintainer asked to keep the first reason where it is noticed and to use it
  when the connection is closed, without a new state. The endpoints already do the second half.
- **Alternatives considered**:
  - Check the time again when closing: another failure shortly before the limit would look like an
    expiry, against Q2.
  - Check the time before the ended mark in `services/admission.py`: the same fault, and it changes
    every caller of a central check.
  - Store the reason beside the ended mark: a new state, which the maintainer excluded.
  - Change only the test: the client would still get the wrong reason, and the fix is small.
  - Let every refusal pass, not only the expiry: a deliberate stop would then be reported and
    logged differently.

## Passing the reason on from the work

- **Decision**: raise it, only for a voice session.
- **Rationale**: the endpoint watches this task and closes with its error. Text mode has another
  caller and isn't part of this feature.
- **Alternatives considered**: a field on the executor that the endpoint reads (a new state); a
  new return value (it changes every caller).

## Proving it

- **Decision**: force the order in tests, and also run the test from the issue 50 times.
- **Rationale**: 150 of 150 unforced runs passed on a busy machine without any fix, so repeating
  alone proves nothing.
- **Alternatives considered**: longer waits (excluded by the issue).
