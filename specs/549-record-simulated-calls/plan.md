# Implementation Plan: Console v2 · Record and play the voice calls of simulated callers

**Branch**: `copilot/feature-console-v2-record-play-voice-calls` | **Date**: 2026-12-29 | **Spec**: [spec.md](spec.md)

## Summary

The console adds the signed recording claim to the permit of the side that answers a call, if the
starter chose it. The runtime accepts it there and records with what Test Lab already uses. The console
keeps the ID of the recording with the result, shows Test Lab's player beside it, and lets the starter
delete all recordings of a call or run through the existing route. The change in the runtime is small: one
claim field, one narrowed refusal and one field in its status.
See [decisions](research.md), [data](data-model.md), [contract](contracts/recording-claim.md) and
[checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy, destructive, irreversible", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because sound that was never kept is now kept for up to 30 days, a refusal in the runtime is narrowed, and recordings can be deleted. No path, role, grant, setting, dependency, model deployment or Terraform is added. Recording needs three things at once: the environment records, the runtime says that it can, and the starter chose it.

Checks: the targeted tests in [quickstart.md](quickstart.md) for the claim, the owner, the choice, missing recordings, access and deleting, then `ci.py check` and the required CI jobs. Both the runtime and the console test the same signed permit (`test_permit_vector.py` on both sides).

Impact: only voice calls whose starter chose it change. A recorded call takes one of the runtime's five places for recordings, and calls of a run follow each other, so a run takes one at a time. The storage grows by at most one recording of 10 minutes for each call, and a run has at most 20 calls. Each start with the choice, and each recorded call, reads the runtime's status once more. Test Lab, text and calls without the choice stay as they are.

Rollout: merging deploys nothing. Before images with this feature go to `int`, an independent agent reviews the finished code (*Risks and deferred reviews*). Then deploy the console first and the runtime second. The console before this feature refuses a status with an unknown field, so in the other order its status page and Test Lab's recording choice would fail until it is updated. Between the two steps the choice isn't offered. If recording is off in `int`, nothing changes until it is switched on through #267. The first recorded call with made-up data is played and deleted as the check.

Success and failure checks: tests prove that nothing is recorded without the choice, that the caller's side is refused with a claim, that the starter and nobody else can delete, that a full, absent or broken recorder changes neither the call nor its scores, that a call isn't lost when the runtime no longer records, and that a deletion before the end of the run is refused and changes nothing.

Recovery: the quickest way back is to switch recording off (`enabled: false`): the choice disappears, and existing recordings still play and expire. To go back to older images, end or cancel recorded calls and runs first, then deploy the runtime, then the console. The older console can't read calls and runs whose starter chose to record, because stored records are strict. They stay unreadable there until the newer image is back. Never edit or delete these records. A corrected newer image is the better way. Records without the choice stay readable, nothing is migrated, and the recordings expire on their own. A deleted recording can't be restored.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex and the existing browser code of the player, all in use already.
Storage: the existing Blob container for recordings and the Cosmos DB containers for evaluation and audit.
Hosting: the two existing container apps. Tests use pytest with in-memory containers, the stand-in for the
runtime's two voice connections, a fake clock, and Playwright. Lint and types: `ci.py check`.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps, containers, storage and grants. No Terraform and no new service.
- **II**: the server checks the role, the choice, the owner and the end of the run. The claim is signed.
  Logs hold identifiers and outcomes only.
- **III**: each task changes the documents and page text that it makes wrong, and the diagram.
- **VI**: five recordings at a time, 10 minutes each, 20 calls in a run, 3 seconds for reading the
  status and the existing limits of deleting.
- **VII**: the runtime's events for recordings and the console's events for playing and deleting are
  reused, with the same outcomes.
- **IX**: tests come first in each task.
- **X**: Enhanced. The reviews are deferred as described under *Risks and deferred reviews*. The approval
  has to name this.
- **XI**: clarify answers name who decided them. Implementation waits for approval.
- **XVI**: the claim, recorder, player, routes and deletion are reused. No history, no copy of the
  recording's state, no new setting.
- **XVII**: see *Pages*.
- **XVIII**: no agent changes.

## Design

### Who is recorded, and for whom

`hold_call` opens the caller's side first and then the side that answers. Only the permit of the answering
side gets the claim, so a call is recorded once and with both voices.

The permit's `actorId` stays the technical name of the call. The runtime uses it to allow one conversation
for each name, so the starter's ID there would make calls collide with each other and with the starter's
own test session. The claim therefore gets a new field `ownerId`, the starter's ID, which only the two
sources of simulated calls have. The runtime makes the owner key from the permit's own tenant and this ID,
so no owner in another tenant is possible. It is the same key with which the console checks who may delete.

In the runtime:

- `domain/conversation.py`: `ownerId` in `RecordingRequest`, needed for `simulated_caller` and
  `quality_run`, forbidden for `test_lab`.
- `adapters/identity.py`: a claim together with `callerSha256` is refused as before
  (`invalid_test_permit`). With only `origin`, it is accepted.
- `services/recording.py`: `decide` uses the new owner. A source that doesn't fit the permit's origin
  isn't recorded, and the call goes on. Calls of a run also have the origin `simulated_caller`.
- `api/status.py`: `simulatedRecordingAvailable`, see next.

Nothing changes in `services/conversation.py`, `speech_parts.py`, `wait_feedback.py` or
`observability.py`, which #546 and #551 change.

### When the choice is offered

A runtime from before this feature refuses the whole call when its permit has the claim. So the new runtime
adds `simulatedRecordingAvailable: true` beside `testRecordingAvailable`, and only while it records. One
function in the console decides, for the pages and for the services: storage for recordings is bound, and a
fresh status that arrives within 3 seconds has both fields as true. Every error counts as no.

It is asked when the page of a voice caller or the question on Quality opens, at the start, and before each
recorded call. If the answer has become no at the start or before a call, the call is made without the
claim. So a runtime that is replaced during a run doesn't make its calls fail. `api/status.py` in the
console leaves the field out of the page status, as it does for Test Lab.

### What is kept

At a start with the choice, the call or run gets a random ID for its recordings, 32 hexadecimal digits. Its
number isn't used, because this ID must never be used again. The ID is stored only if the choice was made and
recording was available. After `ready`, the answering connection knows the ID of the recording or that there
is none. The console checks its form as for Test Lab and stores it together with the ID of the conversation.
A call that was put back before anyone spoke starts again and then names its latest recording. An earlier
fragment is deleted with the run or expires.

### Playing and missing recordings

The console never copies the state of a recording. The player asks the existing route when a result is
opened:

| What the page knows | What it shows |
| --- | --- |
| The call goes on, or it is a text conversation | nothing |
| The result has no recording ID | "This call wasn't recorded." |
| Just ended, not stored yet | "The recording is being stored." It asks again for up to 60 seconds |
| Stored | the player |
| Stored, but incomplete | the player and Test Lab's sentence for an incomplete recording |
| Not found, or without sound | "The recording can no longer be played." |
| The server can't answer | "The recording can't be reached right now." and **Try again** |

`components/lab_recordings.py` gets a second use of its player for one ID, without Test Lab's list in the
browser and without its **Delete**. Test Lab doesn't change.

### Quality

`QualityRuns.start` takes the choice and passes it to `EvaluationRuns.start`. The question offers it only if
the run has a voice caller. The list **Recorded calls** has the caller's name, how the call ended and
**Open conversation** for each call of the shown run that has a recording ID, at most 20. It uses the rows
and the dialog of **Failed conversations**. A position can be opened if it is in one of the two lists.

### Deleting

The page offers **Delete recordings** to the starter once the call or run has ended, has at least one
recording ID and is less than 30 days old. The server decides who is the starter. Only then does the page get
the ID of the run's recordings. The browser calls `DELETE /v1/recordings/runs/{runId}`.

One check is missing in that route today. Between two calls of a run, all recordings so far are stored, so a
request that bypasses the page would delete them and close the deletion. A later call would still be
recorded, and a second request would answer "deleted" although that recording exists. So the console now
looks up the call or run by the ID of its recordings. If it goes on or ended less than 60 seconds ago, the
route answers `409` and starts nothing. By then all permits (30 seconds) have expired. If the record has
expired, the rules of today apply. The owner is checked first, so others still get `404`.

| Answer | Page |
| --- | --- |
| `204` | "The recordings were deleted." |
| `202` | "Deleting…" and the same request again, with growing pauses, for up to 2 minutes. Then "Not all recordings are deleted yet." and **Try again** |
| `409` | "The recordings are still being stored. Try again in a minute." |
| `404` | "There are no recordings left that you can delete." |
| Anything else | "The recordings couldn't be deleted." and **Try again** |

After a reload, the button is offered again until the 30 days are over. Pressing it once more is harmless.
This saves a stored state that could disagree with the storage.

## Pages

Flow: Simulated callers → voice caller → **Record the calls** → **Start call** → the call ends → player above the transcript → **Delete recordings**. Quality → **Run all** → the question with **Record the calls** → start → **Open conversation** in **Failed conversations** or **Recorded calls** → player → transcript → scores. Below **Recorded calls**: **Delete recordings** → question → result in one sentence.

Layout: The choice is a checkbox with "The recordings are deleted after 30 days." directly before the start button, in the panel of a call and in the question on Quality. The player is one block between the outcome and the transcript. **Recorded calls** is a card below **Failed conversations** in the same form. "Only the transcript is kept." shows only before and during a call without the choice. Once the call has ended, "This call wasn't recorded." takes its place, so there is always one sentence.

Reading order: Outcome, then the player or its sentence, then the transcript, then the scores. On Quality the failed conversations come first, then all recorded calls, then **Delete recordings**.

Accessible use: The checkbox has its sentence as its description. The player is the browser's own, has a name with the time of the call, and works with the keyboard. The sentence about a recording and the result of deleting are announced politely, once. The question before deleting takes the focus and gives it back to the button. Everything works in both themes and at 320 px.

## Diagram

Diagram: `docs/architecture.md` gets a Mermaid sequence of a recorded call: the choice, the status check, the claim on the answering side only, the recording in its storage, the ID in the result, playing and deleting. The flow of a voice call there gets the recordings as a second store beside the transcript.

Diagram index: Both stay under "Evaluation Module" in `docs/architecture.md`, next to the flow of a voice call. `docs/management-frontend.md` and `docs/security.md` link to them. The repository has no separate index for product diagrams.

## Risks and deferred reviews

- **Deferred reviews (Q3, constitution X).** The independent review of application, security and privacy is
  deferred until the code is finished. @marvinbuss arranges it and records it in #267. It covers the narrowed
  refusal, `ownerId`, the new check before deleting and who can listen. No image with this feature goes to
  `int` before its findings are resolved. The reviews by the owners stay due before other people get access
  (#297).
- **Listening to a run on a draft (Q2).** The server checks the role, not the run. Accepted for the reasons
  in FR-007 and checked again before other people get access (#297). `docs/security.md` names it.
- **#546 and #551** change the runtime's voice code at the same time. This feature stays out of their files.
  Merge `main` before the first task. Conflicts are likely only in the documents.
- **What `int` still has to show**: that a real call sounds right with both voices. Tests use a stand-in.
