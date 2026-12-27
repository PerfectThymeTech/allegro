# Implementation Plan: Console v2 · Simulated callers: try one text conversation

**Branch**: `copilot/feature-console-v2-simulated-callers` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md)

## Summary

A try is one conversation between a saved text caller and the live version. The management app runs
it in the engine of #126, with its places, storage, technical callers and text client. The caller's
messages come from the model that the runtime uses already, through a second protected path beside
the one for judges. One panel on the Simulated callers page starts, follows, ends and shows a try.
See [decisions](research.md), [data](data-model.md), [the contract](contracts/caller-turn-endpoint.md)
and [checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because a new path sends a caller's instructions and conversation text to a model, and a new kind of conversation text is stored. It adds no role, grant, setting, dependency or Terraform. It is reversible: nothing uses it until #273 switches the evaluation setting on.

Checks: the targeted tests in [quickstart.md](quickstart.md) for each ending, both limits, ending during a slow answer, no free place, two starts at once, a restart, a new live version, hostile answers, roles and logs, then `ci.py check`, one browser journey and the required CI jobs.

Impact: on merge, the runtime has one more path, which refuses everyone, because nobody signs a permit for it. Once switched on, a try causes model calls (see *Model calls*) and can take one of the three places from dataset runs for up to 10 minutes.

Rollout: deploy the runtime first, then the management app, then switch the setting on. #273 does the last step after the reviews below. With an older runtime a try is refused at the start, because that runtime doesn't know the origin.

Success and failure checks: tests prove that without the setting no container is opened, no try can start, no permit is signed and the panel is missing; that the path refuses a missing, expired, reused or foreign permit before it reads anything; and that today's permits and stored runs keep their exact form.

Recovery: remove the setting and restore the reviewed fingerprint from before. Stored tries stay, and an older app doesn't see them, because they have their own record type and IDs. A try that runs while the app stops ends as Error at the next start and isn't repeated.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex, httpx, the OpenAI client and the async Azure Cosmos SDK, all in
use already. Tests use pytest, in-memory containers, a stand-in for the model and Playwright. Each app
runs as one instance, as the engine already assumes.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps, containers and model deployment. No Terraform and no new service.
- **II**: the server checks the role before each start, end and read. The path needs the app's sign-in
  and a permit that is bound to the exact request. Logs, metrics and audit records hold no content.
- **III**: the documents and the diagram change with the code.
- **VI**: message length, turns, minutes, waits and simultaneous calls all have fixed limits.
- **VII**: one log line per try and per call of the path, with codes, counts and duration only.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they
  are marked so. Implementation waits for approval.
- **XVI**: shared code moves instead of being copied. Nothing is built for voice, many callers, scores
  or drafts.
- **XVII**: native controls, words instead of color alone, checked with axe and the keyboard.
- **XVIII**: no agent changes. The fixed rules for callers are new model behavior, so #273 tries the
  callers it needs on the real model before switching on and links the results.

## Design

### One conversation

`services/caller_conversation.py` has one function that holds one conversation of a caller. It gets the
caller's version, a way to send a turn, a way to ask for the caller's next message, a way to store a
message and a check whether it may go on. It returns the ending. It knows neither the page nor the
run, so #167 can start many of them.

1. Open the conversation as a technical caller. The runtime writes the greeting. The minutes start when
   the runtime accepts the conversation.
2. Ask the caller for its next message, with its instructions, mood, language and the transcript.
3. **Goes on**: store the message, send it, wait for the whole answer and store that. One more turn.
4. **Goal reached** or **gives up**: store the message if there is one, don't send it, and end.
5. End when the Goodbye agent has answered. After the last allowed turn ask once more: goal
   reached or gave up wins, and any other message is dropped for the limit of turns.

| What happens | Ending |
| --- | --- |
| The caller says so | Goal reached, or Gave up |
| No turns left | Limit of turns |
| The deadline passes; it cuts the call that is waiting | Limit of minutes |
| The Goodbye agent has answered | Ended by Allegro |
| **End conversation** | Ended by hand |
| Another version is live; checked before each turn and at the end, as today | Live version changed |
| Unusable message, broken conversation, storage failure or restart | Error |

If the runtime is full or can't be reached, also for the caller's next message, the try waits 5, 10, 20,
40, then 60 seconds, as the engine does, but only within the caller's minutes. Nothing else is asked twice.

**Which agent answers**: the greeting comes from the Welcome agent. `agent.changed` in the text stream
names the next one, and it also comes at the end of the greeting. One answer can contain text of two
agents under the same message ID, so the agent is noted when text arrives: a turn returns its texts in
order, each with its agent, and dataset runs read only the texts, as today. The agent's role in the
tested version also says whether it is the Goodbye agent.

### A try in the engine

- **Shared parts**: sending one turn, its permit and the time that is left move from `EvaluationTask`
  into `services/evaluation_talk.py`, and dataset runs use them from there. The origin in the permit
  becomes a parameter.
- **Places**: one object holds the three technical callers. A worker takes one before it takes an item
  and gives it back afterwards. A try takes the one that has been free the longest, or is refused at once.
- **Start** (`services/caller_tries.py`): check the role, the newest version, text only, not archived and
  the live version; take a place; store the run; open the conversation. If the caller already has a
  running conversation, the page shows that one. This is checked in the same step that creates the
  run, so of two starts only one wins. If the runtime is full, the stored run ends and the page says
  that all test slots are in use.
- **Own task**: each try runs in a task of the service, not of the page (Q3) or of the dataset queue. A
  try isn't one of the six open runs.
- **One ending**: an ending is stored only while the run is active, so a second one changes nothing.
  **End conversation** first cuts the waiting call and then stores the ending. It doesn't wait for the
  model. If storage fails, storing is tried again; the conversation has stopped already. A
  message is stored in one step with its run, only while the run is active and unchanged, so nothing
  follows an ending, also not from another instance.
- **Restart**: at the start, the service ends each try that still counts as running as Error, and tries
  again if storage fails. An unexpected error in the task of a try ends it as Error at once. A running
  try that no task of this instance holds, and whose minutes were over more than a minute ago, ends as
  Error at the next read or start, so it can't block its caller. **End conversation** works for it, too.
- **Own IDs**: a try has the ID `try-<number>`, with the number from the counter of all runs. So reading,
  judging or cancelling a dataset run never reaches a try, and the other way round.

### The caller's messages

The path is `POST /v1/evaluation/caller-turn`. Everything that protects the path for judges is shared:
sign-in, permit check, body limits, error form, two requests at once, no request while all five
conversation slots are taken, and the model adapter without tools. Only the format, the fixed rules, the
audience of the permit and the check of the answer are its own.

- The `instructions` of the model request hold the fixed rules, the caller's instructions, mood and
  language. The conversation goes into one user message as JSON. The fixed rules say that it is data and
  that an agent can't change who the caller is, what it wants or how long it writes.
- The answer has two parts, the message and what comes next, in a strict schema. The runtime and the
  management app both check it.
- The path is told only what the caller needs. Success criteria, background, interruptions and
  limits aren't sent.
- The management app signs a permit only for a running try. Tries share its two places for model
  requests with judging and go first, as **Try it** on Judges does.

### Following a try

The panel asks the server every 2 seconds for new messages while a conversation runs and the page is
visible. It uses the console's existing `Interval` and stops at the end. `main` has no page for dataset
runs yet that it could copy; #167 describes the same way for that page. The server checks the role at
each read.

### Model calls

One call per message of the caller, so at most turns + 1: 51 with the largest limit. The agents need as
many calls as in any other test conversation. The minutes limit both.

## Page

Flow: Open Simulated callers → choose a caller → the panel shows its last conversation or says that there is none → **Try one call** → "Starting" → greeting and messages appear one after the other → the caller, a limit or **End conversation** ends it → the result stays as the last conversation, and **Try one call** is there again.

Layout: A card right of the editor from 1440 px on, below that under the editor. Its heading row has the title, the state and the button. While a conversation runs it also has the elapsed time and the answering agent, and **End conversation** replaces the start button. The transcript has the agents on the left and the caller on the right, scrolls inside the card and follows new messages unless the reader has scrolled up.

Reading order: Heading and state, the reason why the button is off, the button, a refusal or error with **Try again**, then the result, the caller's version, the live version and the time, then the messages from old to new, each with name, time and text.

Accessible use: Native buttons with visible labels. The reason why the button is off is text beside it. When the start button becomes **End conversation** and back, the focus stays on that place. The transcript is a labeled log that announces new messages politely while the conversation runs; an old conversation isn't read out. The ending is a status, a refusal an alert. Sides and colors are never the only difference: each message has its name. Testers see text instead of buttons.

Diagram: One Mermaid flow for a try: panel, try service, one of three places, text endpoint, caller-turn endpoint with the model, stored messages, ending. It shows that success criteria never go to the caller.

Diagram index: The flow goes under "Evaluation Module" in `docs/architecture.md`, next to Runs and Judging, and `docs/conversation-endpoints.md` and `docs/management-frontend.md` link to it. The repository has no separate index for product diagrams.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| An agent's answer talks the caller into another role | It is data, there are no tools, and the server counts turns and minutes. The text of a message may still go wrong, which people see on the page |
| Someone else uses the path to write texts | Sign-in of the management app and a permit for one request and one conversation of a technical caller |
| Tries slow down people | The three places stay the limit, and the model is asked only while a slot is free |
| A dataset run keeps all places busy | A try is refused, possibly for longer than a minute (Q1) |
| After a cut call, the runtime finishes the turn that it has begun, as for every text conversation today: up to 20 seconds of work, then saving, then up to 10 seconds of cleanup. In that time an agent can still use a published tool, and the runtime's own copy can get the answer | The try has ended, and it neither shows nor stores that answer. The next try takes the place that has been free the longest; if that is busy too, it is refused and can be started again. Stopping the turn in the runtime would also change the Test page, so it isn't part of this feature |
| A cut request for the caller's next message can keep one of the runtime's two places for model requests until the model answers or its 30 seconds are over | As for judges. Another try or judgment waits and asks again |
| Two instances overlap during a deployment | The runtime works on one turn per technical caller, so three stays the limit, as in #126. The new instance ends running tries as Error. A stored ending shows at once on both, and the old instance stores nothing after it and stops before its next turn |
| Stored conversations have no expiry | As for dataset runs; #273 sets one before switching on (Q4) |

**Deferral, asked with the approval**: the independent security review of the new path and its permit,
and the independent privacy review of the stored conversations of callers, both to #273, which
@marvinbuss owns. He names the reviewers; owning the issue isn't reviewing it. Until both are recorded
there, nobody sets `CALLER_EVALUATION_STORAGE` in an environment or grants access to the evaluation
containers. Reviews of the pull request aren't deferred.

**Why it is inactive everywhere**: without the setting no container is opened, no try can start and the
app never signs a permit for the path. The path is deployed with the merge, but refuses every request
without such a permit before it reads a conversation or asks the model.

## Project Structure

```text
code/backend/src/caller_runtime/
├── api/judge.py                    shared protection, two paths
├── domain/caller_turn.py           new: permit, format, fixed rules, check of the answer
├── domain/conversation.py          the origin simulated_caller
├── services/judging.py             shared limits, one more function
└── adapters/identity.py, composition.py, metrics.py
code/contracts/                     permit examples
code/management/management_app/
├── services/evaluation_talk.py     new: one turn, its permit and the places, moved from the engine
├── services/caller_conversation.py new: one conversation of a caller
├── services/caller_tries.py        new: start, end, read, restart
├── services/evaluation_runs.py, services/judging.py, composition.py
├── models/evaluation_runs.py, models/test_session.py
├── adapters/evaluation_run_store.py, adapters/judge_client.py
├── state/caller_try.py             new: state of the panel
├── components/caller_try.py        new: the panel
└── pages/callers.py, state/callers.py   place it
docs/                               architecture, conversation-endpoints, management-frontend
```

## Complexity Tracking

No violation to justify.
