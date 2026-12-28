# Implementation Plan: Console v2 · Simulated callers: voice callers

**Branch**: `copilot/voice-callers-console-v2` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

A voice call is a try as in #156 whose two sides speak. The management app holds two connections to
the runtime: the existing voice path for Allegro, and a new one that speaks as the caller. It passes
the sound on in real time, decides when the caller speaks, measures the times, keeps the parts and
lets people listen. Start, storage, endings and the panel of #156 are extended, not copied.
See [decisions](research.md), [data](data-model.md), [the contract](contracts/caller-voice.md) and
[checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because a new path speaks with a caller's instructions, and live sound goes to a browser. No role, grant, setting, dependency, model deployment or Terraform is added. It is reversible: only `int` has the evaluation setting, for one person with made-up data, and the image from before turns voice calls off.

Checks: the targeted tests in [quickstart.md](quickstart.md) for endings, interruptions, a full runtime, no recordings, roles and logs with a stand-in for the voice model, then `ci.py check`, one browser journey and the required CI jobs.

Impact: where the evaluation setting is missing, the runtime has one more path, which refuses everyone, because nobody signs a permit for it. In `int` an editor can start calls as soon as the image is deployed. A call takes two of the runtime's five conversations and two of the evaluation's three places for up to 10 minutes. So runs have one place left meanwhile, and two conversations always stay free for people.

Rollout: deploy the runtime first, then the management app. Evaluation is switched on in `int` with its next deployment, for one person with made-up data, so this feature is live there as soon as its image is deployed. Before that, the review agent reads the finished code. The first call in `int` measures the real voice model. With an older runtime a voice call is refused at the start.

Success and failure checks: tests prove that without the setting no call can start and no permit is signed; that each permit works only on its own path; that no recording is requested, also with active storage; and that today's permits, tries and voice tests keep their exact form.

Recovery: deploy the management image from before, or remove the setting and restore the reviewed fingerprint from before. The older image can't read a stored voice call: the page of its caller says that the conversation can't be loaded, and the sweep logs a failure for a call that hadn't ended. Text tries, runs and voice tests aren't affected. The newer image reads the call again. A call that runs while the app stops ends as Error at the next start and isn't repeated; the runtime frees both conversations by itself.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex and `websockets`, all in use already. Tests use pytest,
in-memory containers, a stand-in for the voice and text model, a fake clock and Playwright.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps, containers and model deployments. No Terraform and no new service.
- **II**: the server checks the role before each start, end and read and while someone listens. The
  new path needs the app's sign-in and a permit bound to this caller. Logs hold no content.
- **III**: the documents and the diagram change with the code.
- **VI**: calls, minutes, turns, model requests, listeners, buffers and waits have fixed limits.
- **VII**: one log line per call, with codes, counts and durations only.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the reviews and their order under *Risks and deferred reviews*.
- **XI**: the clarify answers name who decided them. Implementation waits for approval.
- **XVI**: the voice start, frames, places, storage and playback are reused. Nothing is built for
  noise, many callers, scores or playing a call again.
- **XVII**: native controls, words instead of color alone, checked with axe and the keyboard.
- **XVIII**: no agent changes. The spoken caller is new model behavior, so the first call in `int`
  tries it on the real models with made-up data, and #273 links the result.

## Design

### The caller's voice (runtime)

`WS /v1/evaluation/caller-voice` starts a normal voice conversation with `ConversationRuntime.start`,
so admission, limits and cleanup are the existing ones. It differs in three points: the voice model
gets fixed rules with the caller's language and mood instead of those of the agents, there is no
greeting, goodbye or agent work, and no conversation record or recording is made. The caller's side has
no capability client, no delegation update and no work loop, and it ignores a delegation event.

- **Words and voice**: the text model writes what the caller says, with the rules of #156 in a spoken
  form. The voice model speaks these words, as it already does for the agents' answers. So turns,
  goals and interruptions can be counted. The path takes the first voice of `domain/voices.py` that the
  live version doesn't use (Q8).
- **One turn**: the app sends what Allegro has said since the last turn and whether the caller is
  interrupting. The answer is `go_on`, `goal_reached`, `gave_up` or `wait`, and for a free-text
  setting whether the caller interrupts the next answer. Then the sound follows.
- **One call at a time**: the caller's side always has the same technical name, and the runtime
  allows one conversation for each name. So the limit also holds with two instances of the app.
- **Two places**: a call takes two of the evaluation's three places, which runs share, and gives both
  back. The second one only keeps a conversation free, because the caller's side has its own name.
- **Silence**: this side has no limit of silence (Q16). The path restarts the idle clock itself with the
  existing renewal, so admission doesn't change. The app sends a `ping` every 3 seconds, because a
  connection without a message is dropped after 10 seconds. The runtime gives the voice model silence
  as its input, like a quiet microphone (Q19).
- **Model requests**: one at a time, apart from the two places for judges and text callers, and at
  most 200 in a call.
- **Open connections**: the wait for the first message and the number of open connections are limited,
  as on the voice path.

### The call (management app)

`services/voice_conversation.py` holds one call. It knows neither page nor storage, like
`caller_conversation.py`.

1. Open the caller's side, then Allegro's side. If one is refused, close the other: the start is
   refused as in #156.
2. A clock with steps of 20 ms plays each side's sound to the other one, and silence otherwise. It
   takes a step's time when it is really played. After a slow moment it catches up by at most 100 ms,
   which fits the runtime's credit; beyond that the whole call moves on later. Sound is acknowledged
   only when it was played.
3. A side is speaking while its played sound isn't silent. After one second of silence its part is
   finished and is stored with its words, start and stop (Q5). Words and changes of the agent take
   their place in the sound by order of arrival (Q15): they count once the sound that came before
   them was played. Words up to one second late join the last part, and later ones are dropped. A
   change of the agent also ends the part at the next pause of 0.3 seconds, so each part has one
   agent (Q20). Start and stop come only from the sound.
4. When Allegro has finished, the caller takes its turn. On `wait` it asks again after Allegro's
   next part or 15 seconds of silence (Q6).
5. End as in #156: the caller's goal or giving up after its last words (Q9), the limits, a finished
   part of the Goodbye agent that started after the change to it, another live version, **End call**,
   or an error of either side. The first ending wins, both connections are closed, and nothing is
   stored afterwards. A goodbye that the runtime played to its end is stored with the ending (Q18).
   It names the Goodbye agent, because the runtime doesn't report this change of the agent. The app
   checks every second whether another instance has ended the call.

| The runtime ends | Ending |
| --- | --- |
| Allegro's side for silence, or with another goodbye of its own | Ended by Allegro (Q7) |
| Either side for its limit of time | Limit of minutes. With 10 minutes this is about 25 seconds early (Q17) |
| Either side for anything else, or a connection is lost | Error |

### Interruptions

Allegro's answer is all that it says between two turns of the caller. The greeting is the first one.

| Setting | The caller interrupts |
| --- | --- |
| None | never |
| Once, during amounts | once: in the first answer after the greeting with a digit in its words, at the latest in the third |
| Often | every second answer |
| Any other text | when the model said so in the turn before |

For an interruption the app asks for the words once Allegro has spoken for 1.5 seconds, or at the
number, and plays them at once. If Allegro has finished by then, the caller simply speaks, and the
next answer is tried (Q4). How Allegro reacts is its own behavior and isn't changed.

### Listen in

`WS /v1/console/caller-calls/{number}/audio` sends the mixed sound of both sides in steps of 20 ms
and takes nothing. The contract defines who may listen, instead of the check of the voice test, which
needs both roles. The sign-in is checked again every 5 seconds. That notices a sign-out or an ended
session, but not a withdrawn role, which counts from the next sign-in on. Each listener has a buffer of one second; if the browser is slower, the
oldest sound is dropped. At most five people listen to a call. Nothing a listener does reaches the
call. Only the instance that holds the call has its sound. The app has exactly one replica, so another
one exists only during a deployment; there the switch says that listening isn't possible.

## Page

Flow: Open Simulated callers → choose a voice caller → **Try one call** → "Starting" → the parts appear one after the other, **Listen in** can be switched on and off → the caller, a limit, Allegro or **End call** ends it → the result stays as the last conversation.

Layout: The panel of #156. For a voice call, **Listen in** is in the row of the button, the note "Only the transcript is kept" is under it, and **End call** replaces **End conversation**. At 320 px the switch goes below the button.

Reading order: As in #156, with **Listen in** and the note after the button and before the result and the messages.

Accessible use: **Listen in** is a native switch whose label says on or off in words. That the sound stopped or the browser blocks it is an alert beside it. While someone listens, new messages aren't announced, so a screen reader doesn't talk over the call. Testers get the switch, but no start or end button.

Diagram: One Mermaid flow for a voice call: panel, call engine, the two connections, the two voice sessions with the text model, stored parts with times, and listeners. It shows that nothing goes to the recording service.

Diagram index: The flow goes under "Evaluation Module" in `docs/architecture.md`, next to the flow of a try, and `docs/conversation-endpoints.md` and `docs/management-frontend.md` link to it. The repository has no separate index for product diagrams.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| The voice model changes the caller's words or accent | The transcript shows what was really said. The first call in `int` checks it |
| Allegro's words talk the caller into another role | They are data, the caller has no tools, and the app counts turns and minutes |
| Someone else uses the path to make speech | Sign-in of the management app and a permit for one start with exactly this caller |
| During a deployment, two instances of the app exist | One voice call at a time still holds, and **End call** works from both |
| A listener keeps hearing after signing out | The sign-in is checked every 5 seconds. A withdrawn role is noticed at the next sign-in, as everywhere in the app, and a call lasts at most 10 minutes |
| The words of an interrupted part can be a few words off | The times come from the sound and stay exact. The documents say it |
| If the voice model sends a long answer faster than real time, its words run ahead of the sound, and an interrupted part shows more than was heard, and an interruption at a number comes early | The last measurement showed real time, older ones didn't. Accepted for `int`, where the first call measures it |
| A call slows down people | It takes two of five conversations and two of the evaluation's three places. So two conversations always stay free for people |
| Stored calls are kept too long | With evaluation switched on through Terraform, they expire after 30 days (#482). Removing older calls stays a condition for access for other people |
| After **End call**, the runtime cleans up for up to 10 seconds | The call is over within two seconds. A new one can be refused in that time |
| Cost: two voice sessions for up to 10 minutes and at most 200 short text requests | Only an editor starts a call, and nothing repeats |

**Reviews before the first activation**: the review agent reads the finished code before the image goes
to `int`. There, one person uses it with made-up data only.

**Before other people get access**: the security review of the new path, its permit and Listen in, and
the privacy review of the stored calls, both by another person, plus removing older calls. All of them
are in #273, which @marvinbuss owns. Stored calls already expire after 30 days (#482). Reviews of the
pull request aren't deferred.

**Where the setting is missing**: no call can start and no permit is signed. The new paths refuse every
request before they open a voice session or send sound.

## Project Structure

```text
code/backend/src/caller_runtime/
├── api/caller_voice.py             new: the path
├── domain/caller_voice.py          new: messages, spoken rules, check of the answer
├── domain/conversation.py          the permit
└── composition.py, metrics.py, observability.py
code/contracts/permit_vector.py     signed examples, described in README.md
code/management/management_app/
├── adapters/caller_voice_client.py new: the two connections
├── services/voice_conversation.py  new: clock, parts, turns, interruptions
├── services/caller_tries.py, evaluation_talk.py, composition.py
├── api/caller_audio.py             new: Listen in
├── models/evaluation_runs.py, models/test_session.py
├── state/caller_try.py
└── components/caller_try.py, components/caller_listen_js.py (new)
docs/architecture.md, conversation-endpoints.md, management-frontend.md, testing.md
```
