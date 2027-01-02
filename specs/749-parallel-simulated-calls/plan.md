# Implementation Plan: A test run holds two simulated calls at the same time

**Branch**: `copilot/add-several-simulated-calls` | **Date**: 2027-01-02 | **Spec**: [#749](spec.md)

## Summary

A run already has three workers that take its waiting items. Today only one of them makes calls. With
2, a second one does too, with its own caller's identity. The run stores the chosen number, and
**Quality** uses it for the result and the comparison. The runtime gets one small background task
that writes the load line.

Rationale: The workers already know waiting, a full runtime, restarts and a second start for each item. Letting a second one make calls keeps all of this for each call and needs no new loop, queue or lock.

Checks: The new tests of the tasks fail before the code and pass after it, the existing tests of calls, runs, Quality and the log pass, and the repository check, the docs check and Project checks pass.

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, access, security","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

Flow: The editor opens **Run tests**, sees the numbers and the longest time of the run, leaves 1 or chooses 2, and starts. The time changes with the choice. The result names the number.

Layout: The choice stands in the existing dialog between the numbers and **Record the calls**: its name, the two values side by side, and one line below. It uses the existing segmented control of this page. In the result, the number joins the plain text beside the numbers of the run.

Reading order: The question, the numbers and the longest time, **Calls at the same time**, its one line, **Record the calls**, then the buttons.

Accessible use: The control is a named group of buttons with a pressed state, works with the keyboard, and doesn't use colour alone. The result and the comparison are plain text that wraps at 320 px.

## Size

A trial of the whole design needed **244 added and 62 removed lines of product code** in 15 files,
with comments and blank lines. It was formatted and type-checked, ran two calls at the same time, and
the existing tests ran against it ([research](research.md)). So these lines are counted, not guessed:

| File | New | Removed |
| --- | --- | --- |
| `management_app/services/evaluation_runs.py` | 40 | 25 |
| `management_app/state/quality.py` | 36 | 11 |
| `management_app/state/answer_times.py` | 28 | 6 |
| `management_app/components/quality.py` | 18 | 0 |
| `management_app/models/evaluation_runs.py` | 13 | 0 |
| `management_app/services/quality_runs.py` | 13 | 8 |
| `management_app/services/quality_comparison.py` | 6 | 4 |
| `management_app/services/evaluation_talk.py` | 4 | 0 |
| `management_app/services/agent_sound.py` | 3 | 1 |
| `management_app/services/caller_calls.py` | 1 | 2 |
| `management_app/adapters/caller_voice_client.py` | 0 | 1 |
| `caller_runtime/services/load.py` (new) | 60 | 0 |
| `caller_runtime/composition.py` | 11 | 1 |
| `caller_runtime/observability.py` | 8 | 0 |
| `caller_runtime/api/caller_voice.py` | 3 | 3 |
| **Together** | **244** | **62** |

That leaves 56 lines up to the limit of 300, for what the full tests and the reviews still find. Half
as much again would be 366, so the limit holds only because this is a count. If the code would pass
300 lines, the work stops and the maintainer decides. This could then be left out, in this order:

1. The time in the dialog that fits the choice (FR-003), about 10 lines. The dialog would name the
   time of one call after the other, which is too long but never too short.
2. The other run's times in the table of answers (part of FR-018), about 20 lines. With different
   numbers, the table would then compare nothing.
3. The limit of the container (part of FR-012), about 12 lines. The line would always give the
   percentage of one whole processor.

Each of them changes the spec, so none is left out without a decision.

## Technical Context

Python 3.15 with Reflex and asyncio in `code/management`, and FastAPI in `code/backend`; pytest,
ruff and mypy through `ci.py`. Runs are stored as documents in Cosmos DB. No new dependency, setting
or Terraform change.

## Design

**Two calls (FR-001, FR-002, FR-004 to FR-006).** `CALLS_AT_ONCE` in `models/evaluation_runs.py` is the
only place for the highest number. `start` refuses any other number, and the run stores the chosen
one. Once only calls are left, as many workers as chosen make them. The first one needs two of the
app's three places, as today. The second one needs one place and has an identity of its own for the
caller's side. So both calls take four of the runtime's five places, also if somebody tries a single
caller. Storing a call as running checks the number once more. A worker without a place waits and
keeps none that it can't use.

**Identities (FR-008, FR-009).** The caller's sides are `evaluation-voice-caller`, as today, and
`evaluation-voice-caller-2`. Only the second call of a run with 2 uses the new one. The runtime accepts
exactly these two on the address for simulated callers, with the same signed permit and the same
check of the caller's text. Allegro's side keeps `evaluation-1` to `evaluation-3`, one for each call.

**Nothing mixed (FR-007, FR-010).** Each call already has its own `Talk`, its own two connections and
its own stored item, and its sound is kept by run and position. What is shared today is the one field
for the running call. It becomes a list of the running calls, so that a cancel ends each of them.
Everything else of an ending stays as it is for each item.

**Waiting sounds.** The app keeps the sound of up to three ended calls until the judge has heard it.
Two calls can fill this twice as fast, and a sound without a place gives an error of the judge. So the
number becomes three for each call at the same time.

**The time in the dialog (FR-003).** It puts each caller's own limit on the call that ends first, in the
order of the run. That is the longest time the calls can take if enough places are free.

**The result and the comparison (FR-014, FR-015, FR-018).** The text beside the numbers begins with "1
call at a time" or "2 calls at the same time". If the numbers of two runs differ, **Quality** shows the
time of each with its number and no difference. The table of answers then shows the other run's time
instead of "1.7 s slower", and one sentence says why. Verdict, pass rates and the line of the last
runs don't change.

**The load line (FR-012, FR-013).** One task in the runtime starts and ends with the app. Ten times a
second it measures how late it wakes up, and every 30 seconds it writes `runtime.load` if a place is
in use. The limit comes from `/sys/fs/cgroup/cpu.max` in the container. If the file is missing or names
no limit, 100 % is one whole processor and `processor_limit_known` is false. A failure to write is
ignored. The fields are in the [contract](contracts/load-line.md).

**Logs of #717.** Its contract finds the entries of one call by their time, because calls never
overlapped. With two calls, two entries of the same second can belong to either. The runbook will
say so, and to repeat such a run with 1.

**Documentation (FR-017).** `docs/architecture.md` with its diagram, `docs/management-frontend.md`,
`docs/conversation-endpoints.md`, `docs/capacity.md`, `docs/security.md` and the runbooks for
evaluation and monitoring, with how to compare both runs in `int`.

## Risks

Impact: Editors, the run of simulated calls and the runtime's log. A run with 2 needs the same calls and model requests as one with 1, but in about 60 % of the time, so the models get more requests per minute. The sounds for the judge can need about 170 MB of the app's 1 GiB instead of about 90 MB today: six waiting calls instead of three, two running ones instead of one, and the request that is sent. The load line costs about 0.1 % of a processor and 120 lines an hour while conversations run.

| What can go wrong | What prevents it |
| --- | --- |
| Somebody uses the new identity for another conversation | It is accepted only on the address for simulated callers, with the app's workload identity, a signed permit that works once, and the hash of the caller's text. |
| Two calls share sound, words or a result | Separate identities, connections and stored items. Tests give each call its own words and times and compare all of it. |
| Tests leave no place for a person | At most four of five places, counted on the app's side. The runtime still refuses the sixth conversation. |
| The load line shows content or an identity | The log accepts only the listed numbers and one yes or no. A test checks it. |
| The load line disturbs a conversation | No conversation waits for it, and its failures are ignored. |
| More load makes answers slower, and a version looks worse | The result names the number, and times of different runs aren't compared. |

Rollout: No setting or migration. A run with 1 works with every mix of versions. During an update, a runtime from before this change refuses the second identity, and such a call ends as an error. So nobody should start a run with 2 until both apps are updated.

Success and failure checks: In `int`, 20 callers with 1 and with 2, as in quickstart.md. It succeeds if 2 takes at most 60 % of the time, no call ends as an error that it doesn't have with 1, and the load lines are there. It fails if a test conversation of a person is refused while only the run takes places.

Recovery: Choose 1, which is always the default. To go back completely, deploy the images from before. They can't read Quality runs with calls that were started in the meantime, because stored records allow no unknown fields. So first try a small fix, or a revert that keeps the field. No stored data is changed or deleted.

## Constitution Check

Checked before and after the design; no violations.

- **I, II**: the runtime trusts a fixed list of identities and the same signed permit. A refused
  start stays an error, and a full runtime lets the call wait.
- **III**: the pages above change with the code, also the diagram that says one call at a time.
- **VI**: at most two calls for each run, limited waiting and a limited number of kept sounds. The
  limit of five stays. `int` has no capacity target (docs/capacity.md); the measure is SC-001.
- **VII**: the line follows the shared log format, and a test proves that it has no content.
- **IX**: the tests are committed and seen to fail before the code.
- **X**: Enhanced, because the runtime trusts one more technical identity. Threats, failures, cost
  and recovery are above. The owner of the runtime and its security has to review the design before
  the approval, so the approval question asks for both. Nothing further is due before the merge.
- **XI, XIII, XIV**: a person approves before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- **XVI**: one new module for the load line; no dependency or setting.
- **XVII**: as *Accessible use* says, with a browser test for keyboard, themes and 320 px.
- **XVIII**: no prompt, instruction, tool or routing changes, and the verdict rules stay, so no
  evaluation is due. The comparison in `int` happens after the merge.
- The other principles aren't affected.

## Project Structure

```text
code/management/management_app/
├── models/evaluation_runs.py           # the highest number, the field of a run
├── services/evaluation_runs.py         # start, workers, cancel
├── services/evaluation_talk.py         # the identities, who speaks for the caller
├── services/caller_calls.py, adapters/caller_voice_client.py
├── services/agent_sound.py             # places for waiting sounds
├── services/quality_runs.py            # start, the longest time
├── services/quality_comparison.py      # the number of the other run
├── state/quality.py, state/answer_times.py, components/quality.py
code/backend/src/caller_runtime/
├── api/caller_voice.py                 # the two identities
├── services/load.py                    # new: the load line
├── observability.py, composition.py
docs/                                   # the pages named above
```
