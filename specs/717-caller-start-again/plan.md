# Implementation Plan: A test run starts a call once more when the simulated caller breaks first

**Branch**: `copilot/fix-call-error-in-handoffs` | **Date**: 2027-01-02 | **Spec**: [#717](spec.md)

## Summary

If the simulated caller's side fails before anyone was heard and Allegro's side was healthy, the
call goes back to the waiting calls of its run, once. The run then starts it like any other waiting
call. One line in the result names it, and the log of the caller's side names the cause.

Rationale: A run already knows calls that wait, because a full runtime has the same effect. Using this way needs no second loop, no new state and no rule for the empty first conversation, and a restart of the app can't lead to a third start.

Checks: The regression in quickstart.md fails before the fix and passes after it, the other new tests and the existing tests of calls and runs pass, and the repository check, the docs check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged, interaction, interface, data","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

Flow: Nothing new can be operated. An editor starts a run as today and reads its result; a second start happens without a question.

Layout: The line joins the plain text beside the numbers of the run, separated by " · " like its other parts. It appears on the Quality page and in the result on the page of the simulated callers.

Reading order: The verdict, the numbers with the line, then the judges and the failures, as today.

Accessible use: The line is plain text in an existing paragraph, without colour, icon or hint as its only meaning. It wraps like the text around it.

## Size

A trial of the whole design needed **80 added and 34 removed lines of production code** in 11
files, so 46 more than today. Tests and documentation aren't counted. This is within the limit of
about 80 from the [clarify answer](https://github.com/PerfectThymeTech/allegro/pull/718#issuecomment-8298233635).

## Technical Context

Python 3.15 with Reflex and asyncio in `code/management`, and FastAPI in `code/backend`; pytest,
ruff and mypy through `ci.py`. No new dependency, setting, message between the services or
Terraform change.

## Design

**Before the first word (FR-001, FR-002).** `VoiceCall` remembers whether either side was heard.
When the caller's side fails, it decides at that moment: nobody was heard, and no sound waits to be
played. The reasons stay as today: `caller_silent`, `caller_failed` or `conversation_broke`. A time
limit never counts.

**Only the caller's side (FR-003).** The first ending of a call counts, as today, so a failure of
Allegro's side that comes first is an error. If the caller's side fails first, `VoiceCall` ends
Allegro's side with the `stop` that it already sends after a normal call. Only if the runtime
confirms it, Allegro's side was healthy. Without a confirmation within the time of today, both sides
have failed or it isn't clear, and the call is an error. This needs no new waiting time. Allegro's
side of a single try is ended in the same way, and its result stays an error.

**The second start (FR-001, FR-004 to FR-006).** `_converse` in `evaluation_runs.py` puts such a call
back to `waiting`, as it does when the runtime is full, and stores that it was started twice. A call
that has this mark becomes an error at its next failure. Both sides are closed before the change is
stored, and the run takes the call again after its usual pause. A cancelled run keeps its cancelled
call, because a change of an item that has changed meanwhile is ignored, as today. Single tries
don't read the new fact (FR-011).

**The opening stays as it is.** A full or unreachable runtime lets the call wait, and a refused
caller is an error, both without a second start (edge case in the spec).

**The line (FR-007, FR-008).** One function in `run_view.py` names the calls with the mark that have
begun again: "Started twice: E2E 01 Quick order question". Both pages join it to the text that they
show beside the numbers. A stopped run shows no numbers and so no line.

**The log (FR-009, FR-010).** `evaluation.caller_voice` gets the field `cause`. In addition,
`test.live.failure` is now also written if sending to the voice service fails. Today, such a failure
leaves at most `unavailable` in `test.session`, without the reason. A session names a failed send only
once, and a failed read as today. Both are in the [contract](contracts/caller-side-cause.md).

**Tests.** A table in `test_voice_calls.py` covers the runs, with one new start and every case
without one. The unit tests of `VoiceCall`, the client, the line and the two log entries cover the
parts.

The [research](research.md) has the trial and the rejected alternatives.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the second start uses the same permits and checks. The log gets only fixed codes and an
  error class.
- **III**: the pages on architecture, endpoints, the management app, monitoring and evaluation change
  in the same pull request. The documented diagram stays as it is, as the person decided.
- **VI**: at most one more start for each call of a run, in its turn, so calls never overlap.
- **VII**: the field and the codes follow the shared log format, and a test checks that no words
  get in.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: standard track. The change is small, with no change of trust, permissions or sensitive
  data.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. Separate agents review
  the change, and a person merges it.
- **XVII**: one plain sentence in an existing text, as *Accessible use* says.
- **XVIII**: no prompt, instruction, tool or routing changes, and the verdict rules stay, so no
  evaluation is due.
- The other principles aren't affected.

## Project Structure

```text
code/management/management_app/
├── adapters/caller_voice_client.py    # whether the runtime confirmed the stop
├── models/evaluation_runs.py          # the stored fact
├── services/evaluation_talk.py        # an ending can say "before the first word"
├── services/voice_conversation.py     # decides it
├── services/evaluation_runs.py        # puts the call back once
└── state/run_view.py, quality.py, caller_runs.py   # the line
code/backend/src/caller_runtime/
├── adapters/gpt_live.py               # names a failed send
├── api/caller_voice.py                # the cause
└── observability.py                   # the allowed causes
docs/architecture.md, docs/conversation-endpoints.md, docs/management-frontend.md,
docs/runbooks/{monitoring,evaluation}.md
```

## Rollback

Revert the change or deploy the version before it. That version can't read a run in which a call
was started twice, and reads all others. The runbook for evaluation says so, next to the same
limit for earlier features.
