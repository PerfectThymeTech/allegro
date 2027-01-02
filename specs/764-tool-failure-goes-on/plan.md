# Implementation Plan: A tool that fails doesn't end the conversation

**Branch**: `copilot/fix-tool-failure-conversation` | **Date**: 2027-01-02 | **Spec**: [#764](spec.md)

## Summary

Every failed tool call gives the agent a fixed text instead of ending the work. A failed call of a
tool that only reads is closed as "no answer", so the next call works. Each call and all calls of
one answer get a time limit that leaves 5 seconds for the answer.

Rationale: The runtime already tells the agent about refused calls of console tools. Using the same way for every failure repairs the fault at its source, and the checks after a call still end stopped, expired or outdated work.

Checks: The regression in quickstart.md fails before the fix and passes after it, the tests for time, steps, repeated calls and changing tools pass, and the repository check, the docs check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, Ruff and mypy through `ci.py check`.
No new dependency, setting, message or stored field.

## Design

### What the agent hears (FR-001, FR-002)

`_tool` in `services/conversation.py` turns every exception of a call into a result for the agent,
for all tools. The result is recorded as today and keeps its form `failed: <code>. <text>`, which
the evaluation of calls reads. Only these codes are named; any other error becomes `error`.

| What happened | Code | Text |
| --- | --- | --- |
| Time limit, error, unreachable, unusable result | `capability_unavailable` | The tool gave no answer. Say so in a natural way and go on with everything else. You can offer to try again. |
| Unusable inputs | `invalid_capability_input`, `invalid_work_input` | the same |
| Anything else, for example a second call in the same step | `error` | the same |
| Refused | `capability_not_allowed` | This call isn't allowed. Say that you can't do this here, and go on with everything else. |
| Outcome of a change unknown | `capability_outcome_unknown` | It isn't clear whether this or an earlier call worked. Say so, call no tool again in this conversation, and go on with everything else. |

The client also reports some inputs that don't fit a tool as not allowed. The agent then hears the
second text, as today.

### What still ends the work (FR-009)

After a failed call, the same check as today runs (`_gate`). It ends the work after a stop, an expiry,
the time limit of the whole answer or a newer request. When the work is cancelled during a call, for
example by an interruption, it ends as today.

### Time (FR-006)

The work item keeps the seconds that its tools have used. A call gets the smallest of 10 seconds,
what is left of 15 seconds, and the time until 5 seconds before the limit of the whole answer. The
client and the console already respect the deadline that they get. With no time left, the call isn't
made, the agent gets the first text, and its next step offers no tool.

### Steps

An answer has at most eight steps, and a tool call needs one step for itself and one for the answer
after it. In the last steps the agent therefore gets no tools. Until now this applied only after a
handover. Without it, a call there always ended the conversation, even if the tool worked.

Known limit: if the model calls a tool that it wasn't offered in this step, the turn still ends with an
error, as the documents say today. No tool runs then. The model doesn't see the tool in such a step, so
this should be rare.

### The same call (FR-004)

The work item counts failed calls by tool, action and inputs. The order of the inputs doesn't matter.
After two failures the call isn't made again in this answer, and the agent gets the first text.

### Closing a failed call (FR-003, FR-005)

`adapters/capability_client.py` learns from the published version whether the tool only reads.

- **Only reads**: the client closes the failed attempt as `no-answer-<id>` in a task of its own, so that
  it takes no time from the answer. The next call waits for this task within its own time limit. If
  the store failed, the next call isn't made, the agent gets the first text, and closing is tried again.
  A call that an interruption cancels is closed in the same way, so the tool works in the next answer.
- **Anything else**: the attempt stays open, and the client reports `capability_outcome_unknown`. Every
  later call in this conversation is refused with the same code before anything is sent.

An attempt that was never sent, for example because the session had ended, is handled as today.

### Together with #757

#757 counts a request as unanswered only if the text model itself gave no answer. This change never
sets that mark, so a failed tool doesn't count (FR-011). #757 gives the first model at most 6 seconds
if more than 6 are left. With the 5 seconds that stay free, the first model gets all of them. Both
changes merge without a conflict, in either order. Whichever comes second reruns both test files.

### Records, log and remarks (FR-007, FR-008)

Nothing changes: the status line, the record of the call with its outcome, the trace and the
remarks come from the same places as today. `test.work.failure` is written only for work that failed,
so it no longer appears when the agent answers after a failed tool.

### Size (SC-004)

Counted in a trial that passes the linter, the formatter and the type check:

| Product file | New lines | Removed lines |
| --- | --- | --- |
| `services/conversation.py` | 67 | 28 |
| `adapters/capability_client.py` | 51 | 17 |
| `services/delegation.py` | 18 | 1 |
| **Total** | **136 of 250** | **46** |

If it gets larger than 250, these parts can be left out, in this order:

1. Trying to close an attempt again after the store failed (about 4 lines). Tools then stay unavailable
   in that conversation.
2. The limit for the same call (about 6 lines). The limits for time and steps still hold, but FR-004
   would need a new decision.

### Documents (FR-010)

- `docs/conversation-endpoints.md`: the table "When a call gives no result"; the time limits of tools
  next to those of the whole answer under "Model settings"; and the order of `ended` and `error` under
  "Tool status", because a failed tool no longer ends the turn.
- `docs/runbooks/capabilities.md`: what follows after a failed call of each kind of tool.

### Existing tests that change

| Test | Change |
| --- | --- |
| `tests/unit/test_console_tools.py::test_every_other_problem_ends_the_turn_as_today` | Named in the issue. All four cases go on, and the test gets a new name |
| `tests/unit/test_console_tools.py::test_a_refused_call_reaches_the_agent_and_the_turn_goes_on` | New texts; unusable inputs get the first one |
| `tests/contract/test_voice_endpoint.py::test_failed_work_is_no_expiry_when_the_idle_time_was_renewed` | Named in the issue. It simulates the end of the work directly and expects the same, but with another cause than a tool |
| `tests/contract/test_voice_endpoint.py::test_the_first_cause_stays_when_failed_work_ends_the_call_before_the_session_expires` | The same new cause |
| `tests/unit/test_conversation.py::test_capability_dispatch_is_bound_intent_gated_and_never_replayed` | Three failures of a tool that only reads are closed and repeatable. The same three for a changing tool keep what the test expects today |
| `tests/integration/test_tool_status.py`, the two tests for a failed tool | The answer comes instead of the error |
| `tests/integration/test_conversation.py::test_twenty_publications_new_starts_preserve_pin_and_current_revocation` | After a refused call the answer comes instead of the error |
| `tests/integration/test_handover_way_back.py`, the test of the tools in the last steps | Without a handover too, an agent has no tools in steps 7 and 8. The test gets a new name |

## Constitution Check

Checked before and after the design; no violations.

- **II**: every check before a call stays on the server. The agent gets fixed texts and never text from
  the tool, the error or a rule.
- **III**: the two documents change in the same pull request.
- **VI**: every wait for a tool has a limit, and the answer keeps its own time.
- **VII**: records and log keep their fields and content.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: standard track. The change is reversible and touches no permission, sensitive data or cost.
  Due before approval: these documents, which are complete. Due before merge: the failing and the
  passing regression, and Project checks.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. Separate agents review the
  change, and a person merges it.
- **XVI**: no new setting, class or dependency.
- **XVIII**: agents get new texts after a failed call. Nothing is due before the approval or the merge.
  Before a release beyond `int`, a maintainer records a check in Test Lab in the issue: an agent with a
  tool that gives no answer, by voice and by text, as quickstart.md describes.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/services/conversation.py      # texts, failed calls, tools of a step
code/backend/src/caller_runtime/services/delegation.py        # time and failed calls of one answer
code/backend/src/caller_runtime/adapters/capability_client.py # closing a failed attempt
code/backend/tests/unit/test_tool_failure.py                  # new: the regression
code/backend/tests/unit/test_console_tools.py                 # texts, time, steps, same call
code/backend/tests/unit/test_conversation.py                  # closing, tools that change something
code/backend/tests/contract/test_voice_endpoint.py            # another cause of failed work
code/backend/tests/integration/test_tool_status.py            # the answer after a failed tool
docs/conversation-endpoints.md, docs/runbooks/capabilities.md
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored.
