# Implementation Plan: Console v2 · Judges: speech and tone

**Branch**: `copilot/feature-console-v2-speech-tone-judge` | **Date**: 2026-12-29 | **Spec**: [spec.md](spec.md)

## Summary

A new kind of judge listens to the agent in the calls of a run. The console collects the agent's sound in
memory while its worker makes the call. When the call has ended, it sends the sound to one new operation
of the runtime, which asks the speech model and returns a score with one sentence. See
[decisions](research.md), [data](data-model.md), [the operation](contracts/listen.md) and
[checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because sound goes to a second model and the runtime accepts a much larger protected request than before. No setting, container, role, Azure resource or dependency is added. The operation exists only where the speech model of #520 is deployed, and no environment has it yet.

Checks: the targeted tests in [quickstart.md](quickstart.md) with a stand-in for the speech model, `ci.py check` after each task, `ci.py quick` once at the end, and the required CI jobs.

Impact: only runs with a voice caller that has this judge change. Each of their calls makes at most two more paid requests, one at a time. The console needs at most about 90 MB more memory during such a run, and the runtime about 100 MB while it judges one call. People keep their capacity: the runtime listens only while a conversation slot is free.

Rollout: merging deploys nothing. Deploy the runtime before the console. The judge stays off until the maintainer deploys the speech model of #520, and an independent review agent reads the finished code before the first use in `int` (answer Q2, recorded in #273).

Success and failure checks: tests prove that nothing is read into memory before the identity, the permit and the size are accepted, that unusable answers, a long call, a busy model and a missing model give the results of the specification, that the verdict never changes, and that no sound is left after a run or in a log.

Recovery: without the speech model the judge is off, so removing the model stops it. Judgings that are waiting then end in Error after 10 minutes at the latest. A console from before this feature can't read a stored judge of this kind, so switch the evaluation setting off before going back to it. Archiving the judge isn't enough, because its versions stay stored. The runtime can go back at any time.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex, `openai` and `httpx`, all in use already. Tests use pytest,
in-memory containers, stand-ins for both services, a fake clock and Playwright.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps and the model deployment of #520. No Terraform and no new service.
- **II**: the operation has the guard of the other judges, and all of it comes before the body is read. Logs hold no content.
- **III**: documents and a diagram change with the code.
- **VI**: size, length, time, waiting calls and requests at a time have fixed limits.
- **VII**: one event with closed reasons. No sound, text or reason of a score.
- **IX**: tests come first in each task, for what can break.
- **X, XI**: Enhanced. The review of security and privacy is planned before use in `int` (Q2).
- **XVI**: one kind of judge, one operation, no new dependency.
- **XVII**: existing components, keyboard, both themes and 320 px.

## Design

### Runtime: one operation

`POST /v1/evaluation/listen` exists only where the speech model is set. The guard runs in the order of
[the contract](contracts/listen.md). The permit has its own purpose, so a permit for another judge doesn't
open it. The model gets fixed instructions with the editor's text as the system message, and the user
message holds only the sound. So what is said can't become an instruction, and the instructions also say
that everything heard is data. The model has no tools. Only a complete answer with exactly a whole score
from 1 to 5 and one sentence counts. The hash and the encoding of the sound are computed outside the event
loop, so that live calls don't pause.

If #531 is on `main` when this is built, its client for the speech model is used. If not, a small one
for listening is added.

### Console: collecting the sound

The worker already passes each 20 ms of a call to `Listeners`. A subclass keeps only the agent's side,
converted from 24,000 to 16,000 samples a second. This includes the silence in between, so pauses sound as
the caller heard them. Over 10 minutes it drops everything and remembers only that the call was too long.
It is used only if the caller of the call has this judge. Test calls of people and **Try one call** never
use it, so their sound can't reach the model.

### Console: waiting and scoring

After the call has ended, its sound waits under the number of the run and the position of the call. A
timer drops it after 10 minutes. At most three calls wait. A fourth keeps nothing. A call that failed or
was cancelled keeps nothing either.

| State when the call is judged | Result |
| --- | --- |
| text conversation | Not applicable, before anything else |
| more than 10 minutes, or the agent said nothing | Not applicable |
| no sound: waited too long, no place, app restarted | Error, "sound is gone" |
| sound is there | asked at most twice, as in #139. While the model is busy or away, again until the sound is gone |

The console sends one call at a time and in pieces, so sending needs no second copy. It doesn't take a
place from the judges that read. If a request is under way when the 10 minutes end, it may finish within its
own time limit, and the sound keeps its place until then. No new request is made after that. The sound is
dropped when all results of the call are stored.

### Console: no model

When a run is planned, the console reads from the runtime's status whether there is a speech model.
Without one, this judge isn't part of the run, so no result is made and nothing waits. If the status can't
be read, the judge stays in the run and the rules for a model that is away apply.

### Page

Flow: **New judge**, "Speech and tone", a name, **Add judge**. The editor changes the text and saves. In a run the score shows like that of every advisory judge.

Layout: the list, the editor and the dialog stay. The list has one more row with a microphone icon, "Listens to calls · 1 to 5" and "Advisory". The editor shows the notice for a missing model, the sentence that it is advisory, the instructions, the fixed settings as facts, and why there is no **Try it**.

Reading order: notice, advisory sentence, instructions, fixed settings, **Save**. It is the same on every width.

Accessible use: only existing components with their names, focus and keyboard use. The notice and the advisory mark are text, not only color. Nothing scrolls sideways at 320 px.

Diagram: `docs/architecture.md` gets a flow of the sound from the call to the score, with what is dropped when.

Diagram index: the repository keeps none for product diagrams; the document's own section names it.

## Risks and deferred reviews

- The real model has not been heard yet, because no environment has it. Its answers are checked strictly, so a surprise gives Error and never a wrong score. The first run in `int` checks it.
- A restart or a second instance during a deployment loses the waiting sound. The result is then Error.
- A call that reaches its own time limit fails already, so "too long" is rare. The limit still holds.
- The owners' review of security and privacy comes before use in `int` (Q2).

## Project Structure

```text
code/backend/src/caller_runtime/     api/listen.py, adapters/foundry_listen.py, domain/listening.py (new),
                                     api/judge.py, adapters/identity.py, services/judging.py, composition.py,
                                     metrics.py, observability.py
code/management/management_app/      services/agent_sound.py (new), models/evaluation.py, models/judging.py,
                                     services/judging.py, services/evaluation_runs.py,
                                     adapters/judge_client.py, composition.py, state/judges.py, pages/judges.py
docs/                                architecture, conversation-endpoints, security, management-frontend
```
