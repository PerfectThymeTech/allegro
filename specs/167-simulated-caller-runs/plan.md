# Implementation Plan: Console v2 · Simulated callers: runs and results

**Branch**: `copilot/add-simulated-callers-runs` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md)

## Summary

A conversation of a caller becomes a second kind of item in the existing run. The engine of #126
queues, runs, cancels and recovers it as it does today, and holds the conversation with `converse` of
#156. The scoring of #139 reads it like any other finished conversation. One pure function turns the
stored results into counts, rates and the verdict. One new module shows both cards on the Simulated
callers page. See [decisions](research.md), [data](data-model.md), [the contract](contracts/caller-runs.md)
and [checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because one click can start up to 200 conversations of two models, both sides of them are stored, and the judges read them. It adds no role, grant, setting, container, model deployment, dependency or Terraform, and the runtime doesn't change. It is reversible: nothing runs until #273 switches the evaluation setting on.

Checks: the targeted tests in [quickstart.md](quickstart.md) for counting, thresholds, errors, missing scores, cancelling, a new live version, a restart, the limit of 200, roles and logs, then `ci.py check`, one browser journey and the required CI jobs.

Impact: on merge nothing changes for anyone, because no environment has the evaluation setting. Once switched on, a run uses the three places that tries and dataset runs use too, so a try finds no free place more often and is refused, as #156 decided.

Rollout: deploy the management app as usual. The runtime of #156 is enough. #273 switches the setting on after the reviews below.

Success and failure checks: tests prove that without the setting there are no cards and nothing starts, that stored dataset runs are read and written in their exact form, that a missing or unreadable score never gives "Passed", and that a run ends after a restart, a cancel or a new live version.

Recovery: remove the setting and restore the reviewed fingerprint from before, then deploy the older app. It can't read runs with callers: its engine skips and logs them, but its list of runs fails. So the setting stays off until this version is back. Nothing stored has to be changed.

## Technical Context

Python 3.15, Pydantic, Reflex, httpx and the async Azure Cosmos SDK, all in use already. Tests use
pytest, in-memory containers, stand-ins for the models and the runtime, and Playwright. The app runs as
one instance, as the engine already assumes. All code is in `code/management`.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing app, containers and model deployment. No Terraform and no new service.
- **II**: the service checks the role at each start, cancel and read. Logs, metrics and audit records
  hold no content.
- **III**: the documents and the diagram change with the code.
- **VI**: conversations for each run, runs at once, turns, minutes and waits keep their fixed limits.
- **VII**: the log lines of the engine and the judges stay: numbers, codes and counts only.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they are
  marked so. Implementation waits for approval.
- **XVI**: shared code moves instead of being copied. Nothing is built for voice, drafts, prices or a
  list of earlier runs.
- **XVII**: existing components, words beside every color, checked with axe and the keyboard.
- **XVIII**: no agent, judge or fixed rule for a model changes. The judges get a caller's criteria in the
  existing field for the expected outcome. #273 checks that on the real model before switching on.

## Design

### Callers in a run

- **Items**: a run can hold dataset cases and callers together. Each item says which kind it is.
  Everything that depends on the kind asks the item, never the run, so #169 can mix them.
- **Start and estimate**: `EvaluationRuns.start` and `estimate` take datasets, a number of conversations
  for each caller, or both. For callers the service takes all that aren't archived and have the channel
  `text`, in their latest version, and adds one item for each conversation. The first conversation of
  every caller comes before the second of any. The limit of 200 counts all items.
- **What the editor saw**: the page sends the total that it shows. If callers were added or archived
  since, the start is refused and the page shows the new total. So nobody starts more than they saw. This
  is checked before the limit of 200.
- **One at a time**: in the step that creates the run, the store refuses a second open run with callers.
- **Judges**: the run keeps, for each caller, the versions of the judges that the caller names, that
  aren't archived and that fit its channel. `run.judges_of(item)` gives the judges for both kinds.
- **Time**: 10 seconds for each model call, as for datasets, with two calls for each turn of a caller,
  at most the caller's minutes, divided by the three places. The card says "up to about".

### One conversation

`EvaluationTask._converse` branches once: for a case it sends the turns as today, for a caller it calls
`converse`. All around it stays: place, permit, waiting while the runtime is full, storing the state and
the end.

- `converse` checks today only once for each turn whether it may go on. It now checks before every request
  to the runtime: the greeting, each caller message and each new attempt while the runtime is full. So
  after a cancel or a new live version no further request goes out, as for cases. Tries get the same check.

- What `CallerTries` has for this moves to `services/caller_conversation.py`: the names and roles of the
  agents, and asking for the next message with a place at the model. Tries use it from there. A run asks
  as background work, so tries go first. To avoid an import in a circle, the place at the model
  is passed in, not imported.
- The permit says `simulated_caller` for such an item, as for a try.
- The caller's minutes end it with `minute_limit`, which is a finished conversation. An unusable message
  of the caller is the error `caller_failed`.
- **Cancel** works as today: waiting items are cancelled at once, a running one stops before its next turn.
- **Restart** works as today: a started item is an error, a waiting one goes on.

### Scoring

`Judging` builds the same `Talk` for both kinds:

| The judge reads | Case | Caller |
| --- | --- | --- |
| scenario | scenario | summary |
| expected outcome | expected outcome | success criteria, one per line |
| expected agent | expected agent, if any | none, so **Correct handover** doesn't apply |
| transcript | turns and answers | the stored messages |

The last message of a caller can be stored without an answer: it was never sent (goal reached or gave up),
or the caller's minutes were over before the answer came. The judges don't get it, and the number of turns
is the number of messages that the assistant answered, which can be 0. The runtime needs the trace of
every turn that is counted, and an unanswered one may have none. The dialog shows the message.

**Try it** on the Judges page stays with cases (Q7): its list leaves out items of callers, also in a run
with both kinds, and the service refuses them.

### What passed

`services/run_summary.py` has one pure function. It gets the run, its results and the judge versions,
and reads neither storage nor clock. The cards and the list use only its answer, and #169 can use it for
a run with both kinds.

One conversation, the first match wins:

| Situation | Counts as |
| --- | --- |
| It was cancelled, by a person or because the run stopped | Cancelled |
| It broke, also in a run that was cancelled or stopped later | Error |
| A judge that can block didn't pass it: fail, below 4 or unsure | Failed |
| A judge that can block has an error, or no result although scoring has ended | Error |
| It hasn't ended, or a judge that can block has no result yet and the run is still being scored | Open |
| No judge that can block applies | No verdict |
| All judges that can block passed it | Passed |

One judge:

- **Counted** are the conversations that the run gives to this judge and that ended: those of its callers,
  and in a run with cases also the cases. Cancelled ones and those that it doesn't apply to are left out.
- A conversation that broke is an error for it (Q4), unless the judge never applies to that kind of
  conversation. A missing result after scoring is an error too.
- Which judges a conversation has, and whether one applies to its kind, is one question in the code, which
  scoring and counting share.
- **Rate**: passed ÷ counted. It is compared with the threshold in whole numbers, and the shown
  percentage is rounded down, so 94.9 % never looks like 95 %.
- **Nothing counted**: the row says "Doesn't apply to these conversations" and has no part in the verdict.

The run, the first match wins:

| Situation | Verdict |
| --- | --- |
| Waiting or going on | none yet |
| Cancelled, or stopped by a new version or by the engine | Cancelled or Stopped |
| Not all scores are there | Scoring goes on |
| No judge that can block has counted a conversation | No verdict |
| A judge that can block is below its threshold | Failed |
| Otherwise | Passed |

Whether a judge can block, its threshold and its name come from the version of the judge that the run
keeps. If that can't be read, the card shows an error and never a verdict.

### Reading

- `services/caller_runs.py` is what the page talks to: an overview (callers of the next run, estimate, the
  run that is going on, the latest result), start, cancel and one conversation. It checks the role and
  uses `EvaluationRuns`, the store and the pure function. It keeps no state of its own.
- One query finds the newest two runs with callers. At most one is open, so the latest ended one is
  always among them.
- One query in the partition of the run reads all its results.
- While a run goes on, only its counts are read. Results are read once it has ended.

## Page

Flow: Open Simulated callers → **Run** shows how many callers and conversations → choose the number → **Run all callers** → "Waiting" or "12 of 24 done" → optionally **Cancel run** and confirm → "Scoring goes on" → **Latest run** shows the verdict → open a failed conversation → read the transcript and all results → close it and be back at the same place.

Layout: Two cards beside each other between the strip that explains simulated callers and the list with the editor, and below each other on a narrow screen. **Run** has the number field, the total with the time, the voice callers that are left out and the button. While a run goes on, a bar with its text and **Cancel run** take the place of the field and the button. **Latest run** has the verdict and "23 of 24 passed", then number, version and time, then one row with a bar for each judge, then up to three failed conversations. The transcript opens in a dialog.

Reading order: Run: title, number field, total and time, reason why the button is off, button, refusal. Latest run: title, verdict, how many passed, then errors, cancelled ones and those without a verdict, run number, tested version and time, the note about the release gate, judges, failed conversations, number of others. Dialog: caller, how it ended, messages from old to new, results of all judges with reasons.

Accessible use: Native controls with visible labels. The reason why the button is off is text beside it. Progress has a text, and only a change of state (started, scoring, finished, cancelled, stopped) is announced politely, not each count. Refusals are alerts. Verdict, judges and results use words beside color. The confirmation and the dialog keep the focus inside and give it back to the control that opened them. When the button changes into **Cancel run** and back, the focus stays on that place. Testers see the same text without the controls.

Diagram: One Mermaid flow of a run with callers: cards, run service, queue with its three places, `converse` with the text endpoint and the caller-turn endpoint, stored messages, judges, stored results, the counting and back to the cards. It shows that the success criteria go only to the judges.

Diagram index: The flow goes under "Evaluation Module" in `docs/architecture.md`, after the flow of a try, and `docs/management-frontend.md` links to it. The repository has no separate index for product diagrams.

**Following a run** works like following a try: the state asks again with `Interval`, here every 5
seconds, only while the page is visible and a run waits, goes on or is being scored. An answer that is
older than the last one shown is dropped.

**Messages**: no text caller, no run yet, loading, slow, failed with **Try again**, too many
conversations, a full queue, no live version, and the test slots that a run uses.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| One click causes many model calls | Editors only, the total and the time before the start, at most 200 conversations, three at once, one run with callers at a time, and **Cancel run** |
| A long run keeps tries from starting | They are refused with a clear message (#156). The **Run** card says that a run uses the test slots |
| A caller's text tries to steer a judge | The fixed rules of the judges already treat the transcript as data, and judges have no tools. A result can still be wrong, so reason and transcript are one step away |
| A result looks better than it is | One function decides, errors and unsure aren't passed, unreadable data gives no verdict, and rates are rounded down |
| The document of a run gets large | At most 200 small items, and the judges are stored once for each caller. Messages have their own documents |
| Two instances overlap during a deployment | As for dataset runs today: changes check the ETag, and messages and results are only created |
| Stored conversations have no expiry | As for tries and dataset runs; #273 sets one before switching on |

**Deferral, asked with the approval**: the independent security review of what one click can start and
what the judges read, and the independent privacy review of the stored conversations, both to #273,
which @marvinbuss owns. He names the reviewers; owning the issue isn't reviewing it. Until both are
recorded there, nobody sets `CALLER_EVALUATION_STORAGE` in an environment or grants access to the
evaluation containers. Reviews of the pull request aren't deferred.

**Why it is inactive everywhere**: without the setting there is no evaluation container, no engine, no
service for the cards and no card.

## Project Structure

```text
code/management/management_app/
├── models/evaluation_runs.py, models/judging.py   caller items, callers of a run, results
├── adapters/evaluation_run_store.py               messages of runs, newest runs, all results
├── services/evaluation_runs.py                    start, estimate and hold caller items
├── services/caller_conversation.py                shared parts, moved from caller_tries.py
├── services/caller_tries.py                       uses them
├── services/judging.py                            what a judge reads, for both kinds
├── services/run_summary.py                        new: the pure function
├── services/caller_runs.py                        new: what the page asks for
├── composition.py                                 wiring
├── state/caller_runs.py                           new: state of the cards
├── components/caller_runs.py                      new: both cards and the dialog
└── pages/callers.py                               places the cards, result in each row
docs/                                              architecture, management-frontend, testing
```

## Complexity Tracking

No violation to justify.
