# Implementation Plan: Console v2 · Judges: turn-taking check

**Branch**: `copilot/feature-console-v2-judges-turn-taking-check` | **Date**: 2026-12-29 | **Spec**: [spec.md](spec.md)

## Summary

Judges get one more type, `turn_taking`. A small module without any model decides Pass or Fail from the
times of a call. A stored part of a call gets one optional field with the times of its audible stretches,
because today's start and stop of a whole part hide the pauses in it. Only the management app changes.
See [decisions](research.md), [data](data-model.md), [stored form](contracts/stored-form.md) and
[checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, breaking", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: The harness says high-risk, because the stored form grows and an older image can't read the new values. In the constitution it is Standard: no permission, secret, infrastructure or cost changes, nothing is irreversible, and only times and numbers of words are added to a transcript that is stored already. No setting, route, container, dependency or model call is added.

Checks: the tests in [quickstart.md](quickstart.md) with fixed times and generated audio, then `ci.py check` and the required CI jobs.

Impact: every voice call of a run or a try stores the new field, also without the check. The rest concerns only runs with voice callers for which an editor has added the check. It is one more judge of a caller, scores after the call and delays nothing. A new check is advisory. With 2.0 seconds almost every call fails today, so switching the gate on without a fitting limit would fail every run. The slowest answer next to the result helps to choose one.

Rollout: merging deploys nothing. Only the management app has to be deployed. Calls made before that stay "Not applicable" for this check. Evaluation is live in `int` only, with made-up data.

Success and failure checks: tests prove every rule with fixed times, a new version for a changed limit, that a new check never blocks a release, that "Not applicable" doesn't count, that judges and calls stored before keep their exact form, and that known words of a call are in no log, trace or audit record.

Recovery: **an older image can't read any voice call that a newer one stored, also without a turn-taking judge**, because stored records are strict and every such call has the new field. It can't read a turn-taking judge or a result that says the call is too old for the check either. After a rollback such a conversation can't be opened, and the Judges page and the start of a run fail while such a judge exists. Nothing is lost: a newer image reads everything again. So a small error is corrected with a newer image. If the older image is needed, let running calls end and archive the turn-taking judges first. That only makes the Judges page and the start of runs work again. The calls, and runs that used such a judge, can be read again with the newer image. Nothing has to be migrated or deleted.

## Technical Context

Python 3.15, Pydantic and Reflex, all in use already. Tests use pytest, in-memory containers, the
stand-in for the runtime's two voice connections and Playwright.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing app and containers, no Terraform.
- **II**: roles stay as they are. Results quote no words, and no log gets content.
- **III**: the documents and the judging diagram change with the code.
- **VI**: the check reads one stored call and calculates in memory.
- **IX**: tests come first in each task.
- **X, XI**: Standard, so no owner's review is needed. Implementation waits for the recorded approval.
- **XVI**: the judge list, versions, gate, summary and dialog are reused. One new module holds the rules.
- **XVII**: results are words, and each limit has a label and a hint.
- **XVIII**: no agent changes.

## Design

### Rules

`services/turn_taking.py` is pure: it takes the messages of a call and gives the longest wait and, with a
judge, a `Finding`. It looks at all stretches of both sides by time. Values are rounded to a tenth of a
second before they are compared, so a sentence never says "2.0 seconds" for a limit of 2.0 seconds.

| Rule | Measured | Fails |
| --- | --- | --- |
| Answer | From the last sound of a caller's turn to the first agent stretch that starts in or after this turn, before the next one, and goes on after the caller's end. 0 if it had started already | over the first limit |
| No answer | The caller speaks again: until then. The call ends: doesn't count | over the first limit |
| Stopping | A caller stretch starts while the agent is audible: until that agent stretch stops | over the second limit |
| Same time | An agent stretch starts while the caller is audible: until one of them stops | over the third limit |
| Starting again | After an interruption, the first four words of the interrupted sentence come again. All words if it is shorter, at least two. The comparison begins at the agent's next stretch and may go on over a short pause in the same part | if the switch is on |

The first turn with a broken rule is named, and within a turn the rule whose limit was passed first: the
start of what is measured plus the limit. Starting again counts from the start of the repeated sentence.
The sentence has the measured value and the limit. The turn is the caller's. The slowest answer is the
longest wait of the first two rows. A pass names the last turn.

The interrupted sentence is the last one, with at least two words, of what was said up to the next
stretch of that part. A sentence ends with `.`, `!` or `?` and a space.

Known limits: a part without words isn't stored today, so an answer that has sound but no words looks
like none. "Sorry. Your order ..." passes, because only the beginning is compared.

### Judging

`Talk` keeps the messages of a spoken conversation and decides this type itself, so nothing is sent to
the runtime. A text conversation gets the cause `channel`, as today. A call in which any part has no
stretches gets the new cause `no_times`: "This call is older than this check, so its times weren't kept."
Test Lab doesn't offer this type, because it judges test calls of people. The counting stays as it is:
it already leaves "Not applicable" out.

### Measuring

`Speaker` in `services/voice_conversation.py` already decides when a side is audible, with the runtime's
level. It now also starts a new stretch when a side is audible again after at least 0.3 seconds. A
stretch keeps how many words of the part had arrived before it; words that come just before their sound
belong to that sound. The keepers of a try and of a run take the stretches in place of the two times.
The start and stop of a part are those of its first and last stretch, as today.

This file is touched only after #530 has merged, and `state/run_view.py` only after #529.

### How long a caller waited

#532 also calculates this in a small module of its own. If it is on `main` when a task needs it, the
rules use it. If not, the wait stays one function in `services/turn_taking.py`, so that one can go later.

## Page

Flow: Judges → **New judge** → "Turn-taking" and a name → **Add judge** → limits, switch and release gate → **Save** stores a version → a run makes its calls → **Open conversation** shows the result.

Layout: As in the visual decision. The limits are three text fields with a decimal number of seconds, because the stepper only takes whole numbers. "Applies to", "Channels" and "Reads" aren't choices here; one line of facts says "Simulated callers" and "Voice". In place of **Try it**, a note says that this judge checks the calls of a run. The dialog of a conversation gets one line under the sentence: "Slowest answer: 5.4 s".

Reading order: Release gate switch, limits, sentence about talking at the same time, switch for starting again, sentence about it, facts, threshold, **Save**. The gate switch comes first for every judge today, so it stays there. In the dialog: result, sentence, slowest answer.

Accessible use: Each limit has a visible label and the hint "Seconds, from 0.1 to 30.0". The sentence that explains the switch is its description. A refused value names its limit in the text beside **Save**. Everything works with the keyboard, in both themes and at 320 px.

Diagram: The judging flow in `docs/architecture.md` gets one more branch: Turn-taking is decided in the app from the stored times, without the runtime.

Diagram index: The flow stays under "Evaluation Module" in `docs/architecture.md`, and `docs/management-frontend.md` links to it. The repository has no separate index for product diagrams.

## Risks

| Risk | Answer |
| --- | --- |
| #529, #530 and #533 change neighboring lines | `main` is merged before each task that touches them, and their tests run too |
| Words arrive a little before or after their sound | Only times decide the limits. Starting again needs equal first words from the start of a stretch on, four of them for a longer sentence |
| Network delay counts as waiting | Wanted: a real caller waits for it too |
