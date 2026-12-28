# Implementation Plan: Console v2 · Quality: calls of voice callers in a run

**Branch**: `copilot/feature-console-v2-voice-caller-calls` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

A run of the Quality page gets one more kind of conversation: a call. The run's task makes it with the
code of **Try one call**, after the text conversations and one at a time. Its transcript goes to the
judges like the one of a text caller. The page says how many calls there are and marks their results.
Only the management app changes. See [decisions](research.md), [data](data-model.md) and
[checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, data, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because a spoken call can now reach the agents and tools of a draft, and its words are stored with a run. No path, permit field, role, grant, setting, dependency, model deployment or Terraform is added. It is reversible: the image from before leaves voice callers out again.

Checks: the targeted tests in [quickstart.md](quickstart.md) for order, places, cancel, errors, judging and the page with a stand-in for the voice model, then `ci.py check` and the required CI jobs.

Impact: only runs of the Quality page change, and only where the evaluation setting is present. A run gets longer, by up to 200 minutes with 20 calls of 10 minutes. Later runs and single cases wait for it, as they do today. While a call goes on, two of the three places are taken, so **Try one call** is refused as "in use" and one place is left for text. The evaluation still holds at most three of the runtime's five conversations.

Rollout: deploy the management app only. The runtime has what it needs since #363. Evaluation is live in `int` only, for one person with made-up data. The first run with a call there measures the real voice model. The security and privacy reviews in #273 must cover calls with a draft before other people get access.

Success and failure checks: tests prove that no two calls overlap, that both places are free after every ending, that **Cancel run** ends a call within two seconds, that a broken call doesn't stop the run, that only a call can make the gate fail, and that runs stored before keep their form and verdict.

Recovery: cancel a run that has calls or let it end, then deploy the management image from before. It leaves voice callers out of new runs. It can't read a run that has a call, because stored records are strict. So for a draft or version whose newest run has a call, its Quality page says that the storage can't be reached, until the newer image is back or another version is live. An unfinished run with calls would also stop every new run there, which is why it must end first. For a small error, a corrected newer image is the better way. Runs without calls, tries and chats aren't affected, and nothing is migrated or deleted. A call that goes on while the app stops ends as an error, and the run goes on after the start.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex and `websockets`, all in use already. Tests use pytest,
in-memory containers, the stand-in for the runtime's two voice connections from #363, a fake clock
and Playwright.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps, containers and model deployments. No Terraform and no new service.
- **II**: starting, cancelling and reading keep their role checks on the server. A call names the draft
  in its permit like a text conversation of the run. Logs hold no content.
- **III**: the documents and the diagram of a run change with the code.
- **VI**: calls, minutes, turns, places and waits have fixed limits.
- **VII**: the log lines of runs stay, with codes and counts only.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the reviews under *Risks and deferred reviews*.
- **XI**: the clarify answers name who decided them. Implementation waits for approval.
- **XVI**: the call, its connections, the places, storage and judging are reused. Nothing is built for
  listening, noise or several calls at a time.
- **XVII**: "Voice" is a word, not a color, and is part of the name of the button that opens the call.
- **XVIII**: no agent changes. This feature adds spoken evidence to the release gate.

## Design

### One way to make a call

The part of `CallerTries` that opens both connections and holds a `VoiceCall` becomes one function
in the new `services/caller_calls.py`. The try and the run both use it. It takes the caller, the talk,
the agents, what to do with a message, the check before each turn and the check of every second.

`services/voice_conversation.py` isn't changed, because #492 (pull request #516) changes the caller's
sound there. `adapters/caller_voice_client.py` isn't changed either. So the noise of #492 will also be
heard in the calls of a run, without more work.

Both permits of a call on a draft name the frozen copy: Allegro's side to run its agents, and the
caller's side so that the caller gets another voice than the draft. A run on the live version names
none, as today.

### Before the start

`QualityRuns` counts the voice callers that are on, next to the text callers. `EvaluationRuns.start`
adds one item for each of them behind all text items, and only for `purpose="quality"`. The start and
the page use the same numbers:

- The minutes of the calls are the sum of the callers' limits. The time of the run is the time of the
  text conversations with three places, plus these minutes.
- With more than 20 calls the start is refused before a copy of the draft is made. The page says "A run
  makes at most 20 calls. Switch off 3 voice callers." The 200 conversations include the calls.
- Judges of a call are those that fit the channel voice.
- Callers with both channels stay left out, and the question says so.

**Run all callers** uses the text callers only, as today.

### Order and places

The queue still has one worker for each of the three places. These rules are new:

1. A call may begin only when every text conversation of the run has begun or ended. One that was put
   back because the runtime was full hasn't begun, so it goes first. A text conversation that has begun
   is never put back.
2. From then on one worker makes the calls, one after the other. It keeps its place and takes the
   second one as soon as it is free. The other workers finish their text conversation and stop, so no
   text conversation of the run can take a place from a waiting call.
3. After each call, both places are given back and the queue is woken. If the runtime was full, both
   are also given back for the pause.
4. The stored run is checked too: no call is taken while another one of the run is running. During a
   deployment, the new instance fails the running call of the old one at its start, as for text today.
   The old instance sees within a second that its item isn't running any more and ends the call. Until
   then the runtime refuses another one, because the caller's side always has the same name, and the
   next call waits.

### Endings of a call

| What happens | Item |
| --- | --- |
| A natural end or a limit of the caller | finished, with the ending of #363 |
| The runtime is full, away or busy with another call before anyone spoke | waiting again, with the pauses of today |
| The runtime refuses the start, a connection is lost, or nothing is said within the start time of a try | failed |
| Any other error in the call | failed as interrupted, logged with its type only. The run goes on |
| The app stops | failed as interrupted at the next start |
| **Cancel run**, or another version goes live | cancelled |

A call of a run has its own check in `caller_calls.py`, from the opening of the connections to the end.
Every half second it reads the stored run, for at most half a second, and ends the call when the run
is cancelled or the item isn't running any more. Closing takes at most 0.8 seconds, so a call ends
within two seconds from any instance. A read that takes longer is repeated. While the storage doesn't
answer at all, nobody can cancel either, and the call ends with the first answer. Text conversations
still end after their current turn.

Before each part is stored, the call checks that its item is still running, so nothing more is written
once an ending was seen. A part that is written in the same moment as the end can stay. Judges never
read it, because they only read finished conversations.

### Judges and results

- The transcript goes to the judges by turn, as the runtime expects it, and within a turn by start time.
  A caller can have several parts in one turn, and they are joined. A turn that Allegro didn't answer
  stays, with an empty answer. Only the caller's last words without an answer are left out, as in a text
  conversation. Today's code would keep the last part of a turn only and drop every turn without an answer.
- `misfit` learns whether a conversation was spoken. A judge for voice or both channels fits a call, and
  one for text doesn't. Judging and the summary ask the same function, so they always agree.
- **A judge that reads the trace** can't score a call: the runtime stores the handovers and tool calls
  of written conversations only. That concerns every "Tool use" judge and model judges like
  "Grounded answer". This plan says "Not applicable" with the reason "The tool calls and handovers of a
  call aren't stored." Then the judge doesn't count for this call. Without this rule each call ends as
  an error, and the gate fails whatever the draft does. The rule decides what the gate checks, so
  @marvinbuss decides it before the approval.
- Pass rate, thresholds, errors and "Not compared" stay as they are.

## Page

Flow: Open Quality → **Run all** → the question names the conversations, the calls and their minutes → start → the progress counts calls like other conversations → a failed call is in the list with "Voice" → **Open conversation** shows its transcript with times and results. **Cancel run** asks first and then ends a call at once.

Layout: No new part. The question has one more sentence under the total: "2 calls, at most 12 min." "Voice" is a small chip beside the caller's name in the list. The dialog shows the time of each part as in the panel of a try. The card of simulated callers counts text and voice callers.

Reading order: As today. "Voice" follows the caller's name, and the sentence about calls follows the total.

Accessible use: The button of a failed call is named "Open conversation with <name>, Voice". The reason why a run can't start is in the question, as text beside the button that is off. Everything works with the keyboard, in both themes and at 320 px.

Texts that change: the reasons "nothing to run" name simulated callers instead of text callers, "Runs can't call yet" goes from the Quality page, and the question about cancelling says that a call ends at once while written conversations end after their current turn. The Simulated callers page shares that question, but its runs have no call, so it keeps today's text.

Diagram: The Mermaid flow of a run in `docs/architecture.md` gets the calls: text conversations with three places first, then one call at a time with two places, the two voice connections, the stored transcript with times, and the judges.

Diagram index: The flow stays under "Evaluation Module" in `docs/architecture.md`, next to the flow of a voice call, and `docs/management-frontend.md` links to it. The repository has no separate index for product diagrams.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| Three workers hold one place each, and no call gets two | Only one worker makes calls, and the others stop. A test covers it |
| A long run blocks the queue | At most 20 calls. **Cancel run** ends it within two seconds |
| Someone uses **Try** often, so a call never gets its second place | The call keeps its first place, so it needs only one more. A run without any start for an hour stops, as today |
| #492 changes the call at the same time | It changes `voice_conversation.py`, this feature doesn't. Whoever merges second runs both sets of tests |
| Moving the code of a try breaks it | Its tests stay as they are and must pass |
| A spoken call reaches a draft's tools | The call names the copy like a text conversation, and a test proves that both get the same actions |
| Cost: up to 20 calls with two voice sessions each | Only an editor starts a run, the question names the minutes, and nothing repeats |

**Before other people get access**: the security and privacy reviews in #273, which @marvinbuss owns, also
cover calls with a draft. Reviews of the pull request aren't deferred.

## Project Structure

```text
code/management/management_app/
├── services/caller_calls.py        new: opens and holds a call, moved from caller_tries.py
├── services/caller_tries.py        uses it
├── services/evaluation_runs.py     items, limit, estimate, order, places, endings
├── services/quality_runs.py        voice callers and their minutes
├── services/judging.py, run_summary.py, run_reading.py
├── models/evaluation_runs.py, models/judging.py
├── composition.py                  gives the run's task the voice connections
├── state/quality.py, state/run_view.py
└── components/quality.py, components/run_view.py
code/management/tests/              see quickstart.md
docs/architecture.md, management-frontend.md, testing.md
```
