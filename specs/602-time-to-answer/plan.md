# Implementation Plan: Quality shows the time to the answer and has limits for it

**Branch**: `copilot/feature-quality-show-time-to-answer` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

The runtime already measures the time to the answer of each turn and sends it to a client that asks.
The console starts to ask on its simulated calls, stores the times with each conversation, calculates
the values of a run when it is scored, and checks them against limits that an editor sets. The runtime
gets one new field, the time to the first sound. Nothing is measured in the console.
See [decisions](research.md), [data](data-model.md), the contracts for the
[event](contracts/turn-timing.md) and the [limits](contracts/answer-limits.md), and the [checks](quickstart.md).

Rationale: Everything extends what exists: one field in one event, optional fields in the stored run, one small record for the limits, one more reason in the one place that decides whether a run passes. All pages that use this decision follow without own logic.
Checks: `ci.py check` (Ruff, mypy, lock files) after each task and the named test files with pytest. Chromium with axe checks the page. The full suite is the CI check `Project checks`.
Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, breaking", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}
Impact: Runs with simulated calls get new values, and with the block on a slow run fails the gate. Calls of real callers, texts, prompts and permissions of roles don't change. Load and cost stay the same: one small event per turn and at most about 100 KB more in the document of a run.
Rollout: Merging deploys nothing. An independent review comes before the images go to `int` (*Deferred reviews*). Deploy the console first and the runtime second. The block is off until an editor switches it on.
Success and failure checks: After both images are deployed, make one run with calls and compare the answer of one conversation with the runtime's `test.turn` log and its first sound with the recording. Failure signs are "Not measured" in a new run, a rising count of turns without a time, and `test.turn_timing.dropped`.
Recovery: Switch the block off to stop its effect on new runs. An older runtime can be deployed at any time; the first sound then says "Not measured". An older console can't read runs made since, so go forward again. Nothing needs to be migrated.

## Technical Context

**Language/Version**: Python 3.15, as pinned in both applications

**Primary Dependencies**: FastAPI, Pydantic, Reflex, the Azure Cosmos SDK. No new one.

**Storage**: the existing Cosmos containers for runs, evaluation content and audit. No Terraform change.

**Testing**: pytest (unit, integration, contract), Playwright with axe; Ruff and mypy through `ci.py check`

**Target Platform**: Linux containers in Azure Container Apps, as today

**Project Type**: web service (runtime) and web application (management console)

**Performance Goals**: no added wait in a call: the event is sent after the first frame of the answer

**Constraints**: event at most 4 KiB, at most 20 calls with 50 turns in a run, 320 px, WCAG 2.2 AA

**Scale/Scope**: about 1,000 answers in the largest run. Calculating the values takes one sort for each group.

## Constitution Check

Checked before and again after the design: no violations.

| Principle | How the design keeps it |
| --- | --- |
| I, IV, V | Python, existing modules and containers. Both changed interfaces have a contract. |
| II | See *Threats*. The server checks every change of a limit. No secret, no new right for a role, no new exposure. |
| III | The maintained documents and the diagram change with the behavior. |
| VI | One bounded event per turn. The call waits at most 1 s at its end for the last event. |
| VII | A new audit action without content, no new log event. The existing event for a dropped timing stays. |
| VIII, XVIII | No infrastructure and no behavior of an agent changes. |
| IX, X, XI | Each task starts with its tests. Spec, answers and approval come before the code. |
| XIII–XV | One feature directory, branch and pull request. Merging deploys nothing. |
| XVI | One record instead of a new kind of content, no history of limits, no new page. |
| XVII | See *The page*. Browser tests cover 320 px, both themes, keyboard and axe. |

## Design

### 1. The runtime tells when the first sound was heard

`services/turn_timing.py` gets `firstSoundMs` for a voice turn. It starts at the same moment as
`totalMs`. It ends when the first audible frame after the caller's words is sent, a remark or the
answer. `TurnTiming` keeps the moments at which speech started, bounded, and clears them with the
turn. The value is never negative and never above `totalMs`, and it's `null` when `totalMs` is.
#608 changes the same file, so the change stays small. The definition stays the same with #608: the
time ends with the first spoken word of the answer.

### 2. The console asks and keeps the times

- `CallerVoiceClient` asks with `turnTiming` for the side of the agents only. It checks each event
  with the existing `valid_turn_timing` and passes it on in order.
- `VoiceCall` gives each event its turn: a delegated one belongs to the current turn, another one to
  the last turn in which an answer was heard. An event that fits no turn is left out.
- The event of a last answer without a handover comes only when the call stops. The console therefore
  reads for at most 1 s after its `stop`. Without the event, the turn counts as one without a time.
- The number of turns without a time is the number of caller turns, without the last words before the
  caller hangs up, minus the turns with a time.
- The times are written once, together with the end of the conversation, for runs and for calls of a
  single simulated caller.

One known limit comes from the runtime: before the first handover of a session, it can report a wait
that is too short for a turn without a handover. This feature shows that value as it is.

### 3. The values of a run

A new pure module `services/answer_times.py` calculates the values by nearest rank, as the response
time does: the time that at least 50 % or 90 % of the answers don't exceed. `judging` calls it where
it already calculates the figures, once, when the run is scored.

### 4. The limits

`EvaluationService` reads and saves them ([contract](contracts/answer-limits.md)). A run copies them
at its start, only a Quality run with voice calls. If they can't be read, no such run starts.

### 5. The verdict

`run_summary` stays the only place that decides. After the existing checks:

| Judges that block | Block on and a limit missed | Verdict |
| --- | --- | --- |
| any or none | yes | failed |
| one is below its threshold | no | failed |
| all reach their threshold | no | passed |
| none | no | no verdict |

A limit that can't be judged counts as not missed. The gate of a release, Releases, Overview and the
notifications use this verdict already. Fixed sentences such as "A judge that can block a release is
below its threshold" get a variant that names the limit.

### 6. The comparison

A draft uses the finished run of the live version that the page already reads. For the live version,
one new query finds the previous finished Quality run of the same published version. A run on a draft
never matches this query. The words compare the shown values, so equal values never differ.

### 7. The page

Flow: Result of the run → **Time to the answer** → link to the slowest conversation → its times. An editor opens **Set limits** from the same block, saves, and hears that they apply from the next run.
Layout: The block stands below the present numbers in the result card. First one sentence in normal type, for example "Too slow: 90 % of the answers with a handover came within 8.4 s, the limit is 6 s." with the link to the slowest conversation. Below it in quieter type one row for each group, then the counts and which limits applied. At 320 px each row is a list of names and values.
Reading order: Heading, sentence, link, with a handover, without a handover, counts, then **Set limits**. The order in the page and on the screen is the same.
Accessible use: Words, never color alone, say whether a limit is kept. The rows are a table with headings and at 320 px a list. The form is the console's dialog with labels, a hint for the allowed values, errors at the field, focus on the first error and back to the button on closing. The result of saving is announced.
Diagram: One Mermaid time line of a turn in `docs/management-frontend.md`: the caller stops, a remark is heard (first sound), the answer starts (time to the answer), with a text that says the same.
Diagram index: The diagram stands in the Quality section of `docs/management-frontend.md`, and `docs/architecture.md` and `docs/conversation-endpoints.md` link to it. The repository has no separate index for product diagrams.

What the sentence says:

| State | Sentence |
| --- | --- |
| kept | Fast enough: the run keeps its limits. |
| missed | Too slow: the missed limit with its measured value, and that it blocks the release if the block is on |
| some can't be judged | The above, and what wasn't checked and why |
| none can be judged | The limits weren't checked, and why: too few answers or damaged data. |
| run from before | Time to the answer: not measured. |

The conversation shows **First sound** and **Answer**, each with its slowest time, and the turn of the
slowest answer. A tester sees the limits as text and no button.

## Threats

| Threat | Answer |
| --- | --- |
| Somebody without the role changes a limit or the block | The server checks the role of the session on each change, not only the page. A test calls it as a tester. |
| An editor raises a limit to get a slow draft through | An audit record has who, when and the new values. A run keeps the limits with which it started, so a finished result can't be turned. |
| Damaged or missing limits let a slow draft pass | A run doesn't start without readable limits. A damaged record is an error and never "no limits". |
| A runtime sends false or huge values | The event is checked against a strict model with bounds. A wrong one is dropped and logged. |
| Times tell something about a person | Calls are simulated. Only durations, counts and references are stored, for 30 days with the run. |
| Somebody learns of a draft of somebody else | The comparison reads only runs of published versions, or the reader's own draft as today. |

## Deferred reviews

The new permission check and the new reason that blocks a release make this an *Enhanced* change
(constitution X). The plan proposes that an independent agent without part in the design reviews the
finished code for application and security before images with it go to `int`. The approval decides
this. It is recorded in #273, which already lists the reviews of the gate. A person still reviews
before anybody else gets access and before any other environment.

## Project Structure

```text
specs/602-time-to-answer/   # spec, plan, research, data model, contracts, quickstart, tasks, ledger
code/backend/src/caller_runtime/services/turn_timing.py          # firstSoundMs
code/backend/tests/{unit,integration}/test_turn_timing.py
code/management/management_app/
├── models/{test_session,evaluation_runs,answer_limits}.py       # event, stored times, limits
├── adapters/{caller_voice_client,evaluation_store,evaluation_run_store}.py
├── services/{voice_conversation,caller_calls,caller_tries}.py   # give each time its turn, store it
├── services/{answer_times,judging,run_summary}.py               # values, limits, verdict
├── services/{evaluation,evaluation_runs,quality_comparison,run_reading}.py
├── state/{quality,run_view,caller_runs,single_run,answer_limits}.py
└── components/{quality,run_view,answer_limits}.py
code/management/tests/{unit,integration,browser}/ and tests/evaluation_double.py
docs/{management-frontend,architecture,conversation-endpoints,security,testing}.md
docs/runbooks/{evaluation,monitoring}.md
```

**Structure Decision**: Both applications keep their layers. New files hold only what has no place yet:
the limits (model, state, component) and the calculation of the values.
