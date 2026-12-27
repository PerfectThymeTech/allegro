# Implementation Plan: Console v2 · Judges score test conversations

**Branch**: `copilot/console-v2-judges-score-test-conversations` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md) | #139

## Summary

The runtime gets one endpoint that judges one conversation: it asks its text model once, or applies a
rule to the handovers and tool calls that it stores already. The management app gets a judging
service next to the run engine of #126. It remembers the judges of a run, works off the missing
results in the background and stores each one once. The Judges page gets the **Try it** card and one
switch. Everything exists only when `CALLER_EVALUATION_STORAGE` is `enabled`, which no environment sets.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because a new endpoint sends conversation text to a model and results can repeat parts of it. It adds no role, grant, dependency or Terraform. It is reversible: nothing uses it until #273 switches the setting on.

Checks: the targeted tests in [quickstart.md](quickstart.md) for unusable and late answers, restart, orders hidden in a conversation, both permits, roles and the missing setting, then `ci.py check`, the browser journeys and the required CI jobs.

Impact: on merge, the runtime has one more path, which refuses everyone, because nobody signs a permit for it. Once switched on, a run also causes model calls and cost (see *Model calls and time*).

Rollout: deploy the runtime first, then the management app, then switch the setting on. #273 does the last step after the reviews below. With an older runtime, judging waits and ends as Error after 60 minutes.

Success and failure checks: tests prove that without the setting no container is opened, no task starts, no permit for judging is signed, Try it is missing and the fingerprint is unchanged; that the endpoint refuses a missing, expired, reused or foreign permit before it reads anything; and that today's permits stay byte for byte the same.

Recovery: remove the setting and restore the reviewed fingerprint from before. Missing results are made up when the setting returns; judges that need the trace give Error if the runtime has deleted the conversation by then. Switch the setting off before reverting the code, because the older app can't read runs with the new fields or a Tool use judge whose switch is off.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex, the OpenAI and httpx clients and the async Azure Cosmos SDK, all
in use already. No new dependency. Tests use pytest, in-memory containers, a stand-in for the model and
Playwright. Each app runs as one instance.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps, containers and model deployment. No Terraform and no new service.
- **II**: the server checks the role before each read or try. The endpoint needs the app's sign-in and
  a permit that is bound to the exact request. Logs, metrics and audit records hold no content.
- **III**: the documents and the diagram change with the code.
- **VI**: calls, sizes, attempts, tries and waits all have fixed limits, and people come first.
- **VII**: one line per judged run and per endpoint call, with codes, counts and duration only.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they
  are marked so. Implementation waits for approval.
- **XVI**: no queue, no plug-in system for judges, no new setting, no route in the management app.
- **XVII**: native controls, words instead of color alone, checked with axe and the keyboard.
- **XVIII**: no agent changes. The fixed instructions for judges are new model behavior, so #273 tries
  the starter set on real test conversations before switching on and links the results.

## Design

### Who does what

| Step | Management app | Runtime |
| --- | --- | --- |
| Which judges, which conversations | yes | |
| Not applicable: channel, or no expected agent | yes, without a call | |
| Transcript and case | sends them; it has them in the run and the dataset version | |
| Handovers and tool calls | sends the agents of the tested revision with the read-only tools assigned to them | reads its own conversation |
| Correct handover, Tool use | | applies the rule, without a model |
| Judge that asks a model | asks again after an unusable answer | one model call per request |
| Storing | yes | never |

The rules need the endpoint, because only the runtime has their data (Q1). Not applicable doesn't.
The [contract](contracts/judge-endpoint.md) describes the endpoint and the permit.

**How long the trace exists**: the runtime deletes a text conversation some time after its last turn.
Terraform sets 1 day (`text_history_ttl`, 86,400 seconds), and `int` doesn't change that; the runtime's own default
is 30 days. This feature changes neither. So scoring starts right after each conversation, and in Try it
a judge that needs the trace gives Error for an older one. A judge that reads only the transcript or the
case always works, because the run keeps the answers and the dataset version the texts of the caller.

### In the runtime

1. **Permit**. A separate claim model and a separate audience (`<permit audience>/judge`), with the
   same key, algorithm and clock rules. So neither endpoint accepts the other's permit. It names the
   technical caller, only `evaluation-1` to `evaluation-3`, the conversation and the SHA-256 of the
   request body. It is valid for 30 seconds and can be used once.
2. **Reading**. The key of a stored conversation is derived from tenant and caller. Entra user IDs are
   GUIDs, so with these three callers the endpoint can't reach a conversation of a person.
3. **Capacity**. Two requests at a time. Before a model call it looks at the five conversation slots
   and answers `capacity_unavailable` if none is free. The same answer follows a 429 of the model.
   Rules need no model and skip this check.
4. **Model call**. A small adapter with the same endpoint, deployment, credential and bounded transport
   as the agents, `store=false`, no tools, at most 2,048 output tokens and 30 seconds. The normal adapter
   isn't used, because it needs a conversation slot for every call.
5. **Orders in the conversation** (FR-008). Three layers:
   - The `instructions` of the request hold only the fixed rules and the judge's own instructions.
     Transcript, trace and case go into one user message as JSON, so quotes and line breaks in a text
     can't end their field. The fixed rules say that everything in this message is data to judge.
   - The answer has to match a strict JSON schema: result, turn, reason. It is checked again: the
     result belongs to the scale, the turn exists, the reason has 1 to 300 characters in one line.
   - There are no tools, and the caller of the endpoint decides what happens with the answer.

   This protects how the judge works. A text can still try to talk the model into a wrong verdict.
   That's why such judges can't block a release before #157 checks them against people.
6. **Rules**. Turns are counted by the caller's messages; turn 0 is the greeting.

   | Rule | Pass | Fail names | Error |
   | --- | --- | --- | --- |
   | Correct handover | the expected agent spoke or got a handover, and at most the allowed number was applied | the first handover too many, else the last turn | the conversation is gone or was shortened |
   | Tool use | every call was in the list for its agent and, with the switch on, none has a result that starts with `failed:` | the first bad call | the conversation is gone or was shortened |

   Rules always answer Pass or Fail, whatever scale is stored with them. The runtime shortens long
   histories. That can drop tool calls and the messages that number the turns, so both rules and model
   judges that read the trace give Error then. The progress message of an agent is a built-in, reads
   nothing and isn't counted as a tool.

### In the management app

**Run start**. `start` also stores ID and version of every judge that isn't archived and applies to
datasets. An item's judges are therefore fixed.

**Background task** (`services/judging.py`), beside the engine's task and started the same way:

1. Look every 5 seconds for runs with remembered judges and without `judgedAt`, the oldest first.
2. For each finished item and judge, skip results that exist. That is the whole recovery: there is no
   other list of open work. A run that is still going on gives its finished items.
3. Get the result and create it under its fixed ID. If it exists already, keep the stored one.
4. When the run has ended and none is missing, set `judgedAt` and write the log line.

Results are documents of their own. The task writes to the run only after it has ended, so it never
competes with the engine for the run document.

**Two at a time**. One gate with two places covers the background work and tries. Background work
takes a place only when no try waits.

**Attempts and waiting**:

| Answer | What happens |
| --- | --- |
| `unusable_answer`: not in the format, refused by the model, or over 30 seconds | One more request. After the second: Error `no_usable_answer` |
| `capacity_unavailable`, `upstream_unavailable`, or no connection | Wait 5, 10, 20, 40, then 60 seconds. Doesn't count as an answer. After 60 minutes without any success: Error `unavailable` |
| `trace_gone`, `trace_shortened`, `too_long` | Error with this reason, at once |
| Any other refusal | Error `refused` |

The 60 minutes count only while a call waits. They belong to the task, not to each judge, so an
outage doesn't cost 60 minutes for every result. After them each open result gets one attempt until one succeeds. A storage failure stores
nothing and is tried again with the same pauses.

**Try it** (`state/judge_try.py`, `components/judge_try.py`). The server checks the role, takes the
judge from the editor's state, validates it like a save, and uses the same function as the background
task, without storing. The busy answer is shown at once instead of waiting. The whole try, with both
requests, ends after 65 seconds on the server with a clear refusal (SC-004). The limit of 10 a minute
is kept in memory per user ID, which is enough with one instance; a restart forgets it.

**Reading results**. `results(actor, run, item)` for editors and testers. No page calls it yet (Q4).

**Two open points of #414**, both small: after a lost answer, `_send` in `state/judges.py` also
compares the author with the signed-in editor, on the server. The two existing browser journeys check
one more group of fields each.

### Model calls and time

The largest run has 200 conversations and 50 judges, so 10,000 results. If all 50 judges ask a model,
that is **10,000 model calls, or 20,000 if every first answer is unusable**. With the starter set
(three such judges) it is 600, at most 1,200. Rules and Not applicable need none.

Two at a time and about 4 seconds each, an assumption, the largest run takes 5 to 6 hours and the
starter set about 20 minutes. If several of the largest runs wait at once, the last conversations can
expire before their turn; judges that need the trace then give Error. A call whose connection breaks, or that a restart interrupts, is made
again and comes on top. There is no cost limit beyond these numbers; costs are out of scope.

### Page

Flow: Open Judges → a judge is selected → choose a conversation in **Try it**, the newest is chosen first → **Try it** → the card says that it is judging → result, reason and duration appear. Changing the judge or the conversation removes the old result, also one that is still on its way.

Layout: A third card, 300 to 360 px, right of the editor from 1440 px on. Below that it goes under the editor, and below 1180 px the list, the editor and the card stack in this order. The switch **Failed calls count as a fail** is under the rule of a Tool use judge.

Reading order: Heading **Try it** with "Unsaved" when the editor differs from the stored version, the choice of the conversation, the button, then the result as a word or score, "Turn n" with the reason, and the duration. Without a conversation there is one sentence instead: a run is needed first.

Accessible use: Native select and button with visible labels. The button stays focusable while judging and ignores a second press. The result is announced once as status, a refusal as an alert. Result words never depend on color. Reasons are shown as plain text. Testers get no card, and the server refuses them too.

Diagram: One Mermaid flow from a finished conversation to a stored result: run store, judging task, signed permit, judge endpoint, stored text conversation or model, result. It also shows Try it, which stores nothing.

Diagram index: The flow goes under "Evaluation module" in `docs/architecture.md`, next to the flow of the run engine, in the commit that starts the task. `docs/conversation-endpoints.md` links to it. The repository has no separate index for product diagrams.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| A conversation talks the judge into a better verdict | The format holds, the verdict may be wrong. Such judges stay advisory until #157 |
| A reason repeats a text from the conversation | At most 300 characters, stored only with the result, never logged. The content is made up |
| Someone else reaches the endpoint | Sign-in of the management app, a permit bound to one request, and only run conversations can be read |
| Judging slows down people | Two calls at most, none while all slots are taken, and a pause after a 429. The model's quota is shared, so a call that began earlier can still take a part of it |
| Two instances overlap during a deployment | The same result can be asked for twice, but its ID exists once. The first one stays |
| Many judges make scoring take hours | The numbers above are in the documentation. Nothing waits for them before #169 |
| The trace is gone after 1 day | Scoring follows each conversation at once. After an outage of a day, these judges give Error. A longer time is a setting that exists already, and a privacy decision for #273 |
| A judge or case version can't be read | Error `refused` for this result; the others continue |

**Deferral, asked with the approval**: the independent security review of the endpoint and its permit,
and the independent privacy review of the stored reasons and the new use of conversation text, both to
#273, which @marvinbuss owns. He names the reviewers; owning the issue isn't reviewing it. Until both
are recorded there, nobody sets `CALLER_EVALUATION_STORAGE` in an environment or grants access to the
evaluation containers. Reviews of the pull request aren't deferred.

**Why it is inactive everywhere**: without the setting no container is opened, no task starts and the
app never signs a permit for judging. The endpoint is deployed with the merge (Q5), but refuses every
request without such a permit before it reads a conversation or asks the model.

## Project Structure

```text
code/backend/src/caller_runtime/
├── domain/judging.py              new: request, rules, fixed instructions, check of the answer
├── adapters/foundry_judge.py      new: one bounded model call
├── services/judging.py            new: limits, reading the conversation, rule or model
├── api/judge.py                   new: the endpoint
├── adapters/identity.py           check of the judging permit
├── metrics.py                     the new path
└── composition.py                 wiring
code/management/management_app/
├── models/judging.py              new: request, result, remembered judge
├── adapters/judge_client.py       new: permit and request
├── services/judging.py            new: scoring, background task, tries, reading
├── state/judge_try.py, components/judge_try.py   new: the card
├── models/evaluation.py           one field of Tool use, written only when it is off
├── models/evaluation_runs.py, services/evaluation_runs.py, adapters/evaluation_run_store.py
├── state/judges.py, pages/judges.py
└── composition.py                 wiring
code/contracts/judge_vector.py     new: one signed example for both apps
docs/architecture.md, docs/conversation-endpoints.md, docs/management-frontend.md, docs/configuration-guide.md
```

## Complexity Tracking

None.
