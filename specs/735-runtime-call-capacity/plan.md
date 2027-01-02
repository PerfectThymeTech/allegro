# Implementation Plan: Find out how many calls one copy of the runtime can carry

**Branch**: `copilot/add-runtime-call-capacity-feature` | **Date**: 2027-01-02 | **Spec**: [#735](spec.md)

## Summary

One command in `code/backend/tests/load` starts three programs on the same computer: the real
runtime, the stand-ins for its neighbours, and itself with the simulated callers. It holds 5, 20, 50
and 100 calls one step after the other, prints a table and saves the result in a file.

Rationale: The runtime runs as a program of its own, so its processor time and memory can be measured and limited without the callers and stand-ins. A trial outside the repository has shown that this works with the packages that are already installed (see [research](research.md)).

Checks: The unit tests of the figures and of the limit, the short version with five calls in under a minute, the repository check, the docs check and Project checks pass; a full run on an idle computer gives the table for the documentation.

Evidence: {"track":"standard","reason":"intentChanged, interface","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","tasks","current scope"]}

## Technical Context

Python 3.15 in `code/backend`. The command uses `aiohttp` (calls and stand-ins), `uvicorn` (runtime),
`PyJWT` (permits) and `psutil` (processor and memory); all are installed for the backend or its tests
today. Tests: pytest. Style and types: ruff and mypy through `ci.py`. No new dependency, service,
setting, stored field or message.

## Design

The [contract](contracts/command.md) has the options, the table and the limits.

1. **Runtime** (`runtime.py`). It builds `ConversationRuntime` and `create_app` as the environment
   does, with the real adapters for the database, the text model and the voice model. Only their
   addresses lead to the stand-ins. The configuration and the identity of the management application
   are fixed values; permits are really signed and verified.
2. **Stand-ins** (`peers.py`), one small web server:
   - Database: speaks just enough of the protocol of Cosmos DB for the real client, with versions of
     each document and a refusal when the version is old. 20 ms for a read; 30 ms for a write, and
     140 ms for one in a hundred.
   - Text model: 1.3 s for the routing agent, 1.6 s for an answer. So an answer takes 1.6 s without
     and 2.9 s with a handover, and one handover in ten takes 4.1 s.
   - Voice model: first words 1.4 s after it gets a text, then five seconds of sound in pieces of
     20 ms. Every ten seconds it hands over a request. The first request in the measured time asks
     for the handover, so that each call has exactly one, and the answer to it isn't lost in the start.
   - Chance uses a fixed start value, so two runs get the same spread.
3. **Command** (`__main__.py`). For each step: fresh runtime, fresh stand-ins, calls started one after
   the other, two minutes of measurement, stop, and the end of every program, also after an error or
   Ctrl+C. Each piece of sound carries the time at which it was due, so its delay can be read at the
   other end. Requests stop with the measured time; the command waits up to 10 seconds more for the
   answers to them, so that none is missing by chance. Waiting for the runtime's permission to send
   (`audio.credit`) counts as late. Starting the calls of a step has a limit of four minutes and stopping it one of 30 seconds; after that the
   command ends what is left and goes on.
4. **Figures** (`report.py`). Percentiles, added time, verdict, table and comparison as plain
   functions, so that fast unit tests can cover them. What never arrives must not make a step look
   good: a request without an answer counts as slower than the limit, and a piece of sound that still
   waits at the end counts with its delay so far.
5. **Half a processor and 1 GB.** `systemd-run --user --scope` limits the runtime only. If a test of
   that command fails, the step runs without limits and the result says so.
6. **The limit of five as a parameter.** `ConversationRuntime(max_calls=5)` passes the number to the
   two services that hold a fixed five: the admission of calls and the watch over calls that end.
   It's an argument of the constructor and not a setting, so no environment can change it. The stored
   record also allows five at most. The command raises that in its own process, and the product's
   model stays as it is.
7. **CI.** The test `tests/load/test_call_capacity.py` runs the command with five calls for 15
   seconds. It's a normal backend test, so the job `runtime` runs it without a change of the workflow.

## Size

| Part | Lines, estimated |
| --- | --- |
| Product code, new | about 13 (limit: 30) |
| `runtime.py` | 90 |
| `peers.py` | 210 |
| `__main__.py` | 200 |
| `report.py` | 100 |
| Command in total | about 600 |

The trial needed 300 tightly packed lines without options, files and comparison. If the command grows
beyond 600 lines, these parts could be left out, in this order:

1. The comparison with an earlier file (about 45 lines). Both files would be compared by hand.
2. The two options that make a stand-in slower (about 10 lines). Only the tests need them.
3. Limiting the processor automatically (about 20 lines). The documentation would give the command.

Not without loss: the database that the real client talks to (about 70 lines). Its client uses
processor time, and the collisions of writes come from there.

## What the result can't show

- The connections to the stand-ins aren't encrypted, so the processor time for that is missing.
- Reading the configuration and the sign-in of the management application cost almost nothing here.
- A processor in Azure can be faster or slower than the one of the computer.

`docs/capacity.md` says this next to the table.

## Left out on purpose

- Starting many calls at once. The trial lost calls that way, but it's another question than the one in the issue.
- A test that fails when the numbers get worse. CI computers differ too much (FR-009).
- Any repair of what the measurement finds (out of scope).

## Risks

| Risk | What the design does |
| --- | --- |
| The answer after a handover waits for one second of silence, on purpose. It would look like slowness | Exactly one of the twelve answers per call has a handover, so it stays out of the 90 % value. The documentation explains the 99 % value |
| The callers or stand-ins are the slow part | Both measure their own delay. Above 20 ms (99 %), the step is marked as not reliable |
| Starting 100 calls takes long and exceeds 15 minutes | In the trial, 100 calls took 141 seconds, so a full run takes about 13 minutes. A step has a limit of four minutes for starting; then it goes on with the calls that are ready and counts the others as not started |
| The stand-in for the database accepts something the real one refuses | It covers only the requests that the runtime sends, and answers every other one with an error |

## Tests

- Unit: percentiles, added time with overlapping model times and with a slower model (SC-003), the
  verdict at and just above each limit, the comparison, the warning for another computer.
- Unit: admission and the watch over ending calls refuse at `max_calls`, and at five without it.
- Integration: a runtime without the parameter refuses the sixth call (SC-005).
- Load: the short version ends in less than a minute with no lost call, and its result has every value
  of FR-004 and no identity or content. A refused call makes it fail with the reason. No process is
  left behind after the command is stopped.
- By hand: a full run on an idle computer, and a second one with a slower database for the comparison.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the limit can't be changed by a setting. The command listens on 127.0.0.1 only and uses
  invented content and keys made for each run.
- **III**: `docs/capacity.md` and `docs/testing.md` change with the code. No boundary or flow of the
  product changes, so there is no diagram.
- **VI**: the feature measures the limits that this principle asks for, and changes none.
- **IX**: tests come with each part; the figures are tested before they are used.
- **X**: Standard, because only maintainers get something new and nothing in an environment changes.
- **XI, XIII, XIV**: a person approves before any code. Separate agents review the change, and a
  person merges it. Only files of this feature, `code/backend` and `docs/` change.
- **XV**: no new dependency and no change of a workflow.
- **XVI**: no new service. Three of the four files exist because there are three programs.
- **XVIII**: no prompt, instruction, tool or routing changes, so no evaluation is due.
- The other principles aren't affected.

## Project Structure

```text
code/backend/
├── src/caller_runtime/
│   ├── composition.py            # max_calls, passed on
│   └── services/
│       ├── admission.py          # five becomes max_calls
│       └── cleanup.py            # five becomes max_calls
└── tests/
    ├── load/
    │   ├── capacity/
    │   │   ├── __main__.py       # the command and the callers
    │   │   ├── runtime.py        # the real runtime
    │   │   ├── peers.py          # the stand-ins
    │   │   └── report.py         # figures, verdict, table, comparison
    │   └── test_call_capacity.py # the short version
    └── unit/
        ├── test_admission.py     # the parameter
        └── test_capacity_report.py
docs/
├── capacity.md                   # the results and how to run the command
└── testing.md                    # the entry for the command
```
