# Implementation Plan: One slow read of the stored state doesn't end a running call

**Branch**: `copilot/fix-slow-read-state-error` | **Date**: 2027-01-02 | **Spec**: [#709](spec.md)

## Summary

When a check of a running call is slow or fails, the runtime repeats it for up to 5 seconds.
Meanwhile the call goes on with the last confirmed state. All parts of a call share this one
repeat, and the log gets one line for it.

Rationale: The rule belongs in the admission service, because every check of every kind of call goes through it. One shared repeat for each call gives one start of the 5 seconds, one end and one line in the log.

Checks: The regression in quickstart.md fails before the fix and passes after it, the other new tests and the existing tests of calls pass, and the repository check, the docs check and Project checks pass.

Impact: Running calls survive short disturbances of the store or the sign-in service. In exchange, a withdrawal that is stored during a disturbance takes effect up to about 5 seconds later than today. Starts, writes, messages and stored data stay as they are.

Rollout: With the next normal deployment of the runtime, first to `int`. There is no setting and no migration, and old and new versions can run side by side.

Success and failure checks: After the deployment, repeat the recorded run of 20 calls in `int`. It succeeds if no call ends because of a single check; lines of `test.check` with `recovered` show calls that were saved. It fails if a call ends with the cause `state_store` without a line `unavailable`, or if a call goes on after a confirmed refusal.

Recovery: Revert the change or deploy the version before it. Nothing stored has to be restored.

Evidence: {"track":"high-risk","reason":"intentChanged, interface, security","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","impact","rollout","success and failure checks","recovery","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, ruff and mypy through `ci.py`. No
new dependency, setting, stored field or message to the browser or console.

## Design

The exact rule, with all limits, is in the [contract of the check](contracts/running-call-check.md).

**What one check is.** It reads the store, compares slot and owner, applies the local limits
(stopped, time over) and, where the once-per-second check is used, verifies the identity. It has
0.9 seconds, as today. No answer from the sign-in service counts like a slow store (Q2).

**The repeat (FR-001, FR-002, FR-003).** The first slow or failed check of a running call starts
one task, which all parts of this call share. It repeats the whole check, with a pause of 0.25
seconds after each failure. It ends with the first of these:

- a whole check of any part of this call succeeds, whenever it began, and the call goes on. Where
  the identity is checked, a successful read alone isn't enough;
- a check reports a refusal, or the runtime itself knows that the call was stopped or its time is
  over, and the call ends for that reason;
- 5 seconds have passed since the first bad check began, and the call ends as
  `authority_unavailable`.

Before a call has begun, there is no repeat, and the limits of a start apply as today.

**What an answer of the store means (Q13).** Other replicas and the manual recovery can only fence
or release a slot of this runtime, and that is final. All other changes to it are the runtime's own
writes. So for all three parts of an answer the order of the reads is irrelevant:

- **The call may go on**: any successful read is enough.
- **Released, fenced or with another owner**: the call that waits for this read ends at once. Only
  a read that began before the call was running says nothing about it.
- **Values that change**, such as the number that an interruption raises (`generation`), the agent
  and the idle time: if an own write has finished since the read began, the state of that write
  counts. A call therefore can't fall back to an older state.

**The last confirmed state.** For reuse, the admission service keeps one state from its reads and
own writes: the one whose read or write began last, because its age counts from there. A read that
overlapped an own write isn't kept. If the answer of a write is lost, the read that confirms the
write takes its place. While an own write is under way, or after one has failed until the next
successful read, the kept state isn't fresh, as today. A call can still go on with it during a
disturbance. Also as today, a read that began during a write may be used again until the next own
write begins or ends. So a write that takes long causes no extra reads (Q14).

**Sound and other output (FR-005).** They use a state that is at most half a second old, as
today. If it is older, all calls share one new read and wait for it at most 0.1 seconds. Then
they go on with the last confirmed state and the local limits. During a repeat they don't wait.
A call that the runtime itself has stopped is refused before any read, so its end doesn't wait
for a slow store, and the part that caused the end keeps its reason.

**The work of an agent (FR-006).** The checks right before a tool and before a request to the
model use `check_work` instead of `check_output`. In a running call, both follow one rule:

- If a state that may be used again was confirmed by the store less than half a second ago and this
  call has no repeat, it is enough, as today. There is no read.
- If it is older, the check joins the shared read, or begins one, and waits for it. A read that
  succeeds is enough, also if it took longer than half a second: the age only decides whether an
  earlier state may be used again.
- During a repeat, it waits for a check that succeeds, until the agent's time is over at the
  latest.

Unlike sound, these checks never go on with an older state. After them, recording the attempt
reads and writes the store as today, before anything is sent. The other checks of an agent's work
behave like output.

**A silent model in a text conversation (FR-002, FR-003).** While a check is being repeated,
`text_conversation.py` waits for the model and for the end of the repeat at the same time. If the
repeat gives the call up or finds a refusal, or if the call is stopped, the open work is cancelled
and the conversation closes with that reason. Without a repeat nothing changes, so a quiet
conversation isn't checked more often.

**The once-per-second check** keeps its rhythm. It waits for the repeat, but reacts to the end of
the call at once.

**The reason of the end (FR-002).** `gpt_live.py` passes `authority_unavailable` on. Today it
turns this into `live_unavailable` or `live_context_unavailable`. The browser then gets
`upstream_unavailable` with the reason `authority_unavailable`. Today it gets the reason
`model_unavailable`, or `internal_error` if the context couldn't be added. All of them exist, and
no message changes its form. An agent's work and its tools also turn every error into a general
one. If the admission service has given the call up, `process_next` in `conversation.py` therefore
raises `authority_unavailable` instead of sending `work_unavailable` (Q12). `test.slot` then says
`state_store`. All other failures of an agent keep their message.

**The log (FR-007, FR-008, FR-009).** When the repeat ends, the admission service reports it to
the composition, which writes [`test.check`](contracts/check-event.md). The composition looks up
the correlation ID of the call when the repeat begins, because a call that ends during a
disturbance may be gone when the line is written. The line is written exactly once, also if the
repeat is cancelled before its first step. If several calls share one failed read, each
repeat starts in the trace of its own call.

## Risks

| Risk | Answer |
| --- | --- |
| A call goes on although its right was withdrawn elsewhere | At most about 5 seconds more, and only while the store or the sign-in service gives no answer. The next answer ends it. A tool or a model request begins with a state that is less than half a second old, as today, or after a check that has just succeeded, and it waits during a repeat. |
| Another replica takes over the slot while the call goes on | It does so 20 seconds after the last sign of life, which the runtime stores every 10 seconds. If the store stops answering, a voice call or a simulated caller has ended about 16 seconds after the last one at the latest. A text conversation that waits for a silent model has no check in this time, so it can last longer, until the agent's time is over, as today. |
| Someone causes disturbances to keep a call alive | The 5 seconds can't be extended without a successful check, and a stop or the time limit works without the store. |
| The repeats add load to a slow store | One repeat for each running call, one read at a time, with a pause. That is at most about 20 reads in 5 seconds for each call. |
| Private text gets into the log | The line has only fixed codes and a number. A test puts a private text into the store's error. |

**Cost**: a healthy call reads the store no more often than today, and a tool or a model request
doesn't wait longer. The check once per second and every write now refresh the state that the
other checks use, so some of their reads are no longer needed. Extra reads and extra waiting happen
only during a disturbance.

**Limits that stay**

- A text conversation has no check once per second. If no check is being repeated, a quiet one
  notices a refusal or a slow store only at its next check, as today.
- A write that fails still ends the call. Writes are out of scope.
- A read that takes between 0.1 and 0.9 seconds is no disturbance and isn't logged.

## Tests

New tests are in `tests/integration/test_slow_state_read.py`, with real endpoints and a store
that disturbs only the reads of checks. The cases of the service itself are in
`tests/unit/test_admission.py`. Two existing tests expect an end after about one second and change:

- `test_authority_watcher_callback_cannot_block_rechecks_indefinitely` there gets the new limit.
- `test_a_store_outage_ends_the_test_and_the_sweep_releases_its_slot_afterwards` in
  `tests/integration/test_slot_release_failures.py` has an outage of 4 seconds, which a call now
  survives. The outage gets longer, and every assertion stays.

The
[research](research.md) has the trial and the rejected alternatives.

## Constitution Check

Checked before and after the design; no violations.

- **II**: a confirmed refusal still ends the call at once, and a tool or a model
  request begins only with a state confirmed less than half a second ago, as today, or after a
  check that has just succeeded, and never during a repeat. What changes is the time without any answer, from about 1 to 5 seconds.
- **III**: the architecture page and the runbooks for monitoring and scaling change with the code.
  No boundary or flow between services changes, so there is no diagram.
- **VI**: the repeat is bounded in time and number, and only reads are repeated.
- **VII**: the entry follows the shared log format.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: Enhanced, because a call may act for longer on a right that was withdrawn. Threats,
  failures, cost and recovery are above. The owner of the runtime and its security has to review
  the design before the approval, so the approval question asks for both.
- **XI, XIII, XIV**: a person approves before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- **XVI**: no new module or setting. The repeat replaces the lock around the shared read.
- **XVIII**: no prompt, instruction, tool or routing changes, so no evaluation is due.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/
├── services/admission.py               # the repeat, the last confirmed state, the checks
├── adapters/admission_repository.py    # slow or refused, as the cause of a failed read
├── adapters/workload_identity.py       # no answer is told apart from a wrong identity
├── services/conversation.py            # keeps the reason if the call was given up
├── services/text_conversation.py       # a repeat also ends the waiting for a silent model
├── adapters/gpt_live.py                # passes authority_unavailable on
├── adapters/capability_client.py       # fresh state or confirmed check before a tool
├── adapters/foundry_text.py            # the same before a model request
├── composition.py                      # writes the line with the ID of the call
└── observability.py                    # the new log entry
code/backend/tests/
├── integration/test_slow_state_read.py # new
├── unit/test_admission.py              # one test changes, cases of the service
├── unit/test_observability.py          # the new entry
└── other tests                         # only stand-ins for the checks that need the new call
docs/architecture.md, docs/runbooks/monitoring.md, docs/runbooks/scaling.md
```
