# Research: A refused voice start gets a second attempt

## The refusals in `int`

@marvinbuss read the logs of the 13 refusals and
[reported](https://github.com/PerfectThymeTech/allegro/pull/697#issuecomment-8283848562):

- A refusal comes within about half a second after the connection opens. Two attempts and the
  pause fit easily into the ten seconds.
- The refusals look random. Most next starts worked, and one that came 8 seconds after a
  refusal was refused again. A pause of more than one second would gain nothing.

## Trial of the design

The results come from a scratch copy of the backend outside the repository. The voice service
was a stand-in, and nothing was measured in `int`.

| Case | Before | With the planned change |
| --- | --- | --- |
| Refused with `model_not_deployed`, `rate_limit_exceeded` or an unknown code | start fails | begins at the second attempt |
| HTTP 429 or 503, no connection, sending fails, or connection breaks | start fails | begins at the second attempt |
| HTTP 401 or 403, `invalid_api_key`, invalid JSON, wrong event, or answer too large | start fails, one attempt | the same |
| Both attempts fail | one attempt | two attempts, the call ends with an error, and the next one can start |
| Time left is shorter than the pause, the first connection can't be closed, the runtime learned during the pause that the call ended, or the second attempt can't be recorded | one attempt | the same |
| The second attempt gets no answer | not tried | ends 10 seconds after the start began |
| The start is cancelled during the pause or the second attempt | not tried | connections closed, slot freed |
| The result of the second write stays unknown, whether it was stored or not | not tried | nothing is sent; slot freed, by the sweep if the write was stored |
| The connection breaks after the session has begun | not tried | call ends, no second attempt |
| Composed runtime, one refusal, then a normal stop | error instead of a greeting | call begins and ends without a failure entry |
| Voice of a simulated caller, one refusal | error | begins |

- **Existing tests.** In the files about voice starts, admission, slot release and the log,
  only two tests failed with the change, and both expect a single connection:
  `test_gpt_live_unknown_connect_never_retries_or_claims_zero_allocation` and
  `test_gpt_live_start_refused_by_the_provider_names_only_its_fixed_code`.
- **Going back.** The version of today read a stored call whose voice start needed the second
  attempt.

**Not covered**: a real refusal by the service, and the rest of the backend tests. CI runs
these tests.

## Decisions

**D1: One write settles the first attempt and records the second.** The store allows only one
open voice attempt and settles an unconfirmed one only when the call is released.

Rejected: a separate write that settles the first attempt. It needs a second exception in the
store and one more round trip, and it leaves a moment in which the call has no open attempt.

Rejected: recording the second attempt under the first one's record. The record would then no
longer show that two requests were sent.

**D2: The second attempt is made in the adapter.** Rejected: starting the whole call again. The
permit can be used only once, and the time limit would begin again.

**D3: A short fixed list for refused sign-ins in `error` events.** I found no published list of
the service's codes, so this list is an assumption. If a code is missing from it, such a start
makes one useless second attempt and fails as today. HTTP 401 and 403 are certain.

**D4: An own log entry.** Rejected: `test.live.failure` for the first failure. A call that works
would then look failed, which Q3 excludes.

**D5: A connection that our side ends because of a malformed or too large frame** counts as an
invalid answer, not as a broken connection. The close codes 1002, 1007 and 1009 show this.
