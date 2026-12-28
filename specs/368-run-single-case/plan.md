# Implementation Plan: Console v2 · Quality: run a single case

**Branch**: `copilot/feature-console-v2-run-single-case` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md)

## Summary

A single run is a normal run of the engine with one item and its own mark. The choice of the target, the check
and the frozen copy of a draft move out of the Quality service into a part that both use. The existing
conversation dialog gets a place for the choice, the answer and the button.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, data, access, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because unpublished drafts are used in a new kind of run and their conversations are stored. It adds no role, container, setting, model deployment, dependency or Terraform, and the runtime doesn't change.

Checks: the targeted tests in [quickstart.md](quickstart.md): the Quality result before and after a single run, both targets, another person's draft, a second run, changes since the dialog opened, errors, roles and logs; then `ci.py check`, one keyboard journey in both themes and the required CI jobs.

Impact: on merge nothing changes for anyone, because no environment has the evaluation setting. Where it is set, editors get one button for each text case.

Rollout: only the management app, in v2. The button follows the evaluation setting, which stays off until the reviews below are recorded.

Success and failure checks: tests prove that the Quality page shows the same result before and after a single run, that an error or a missing score is never "Passed" or "Failed", and that the server refuses testers, other people's drafts and a second single run.

Recovery: revert the change. No environment has stored runs. Where a test environment has single runs, delete them before the app goes back, because an older app can't read their mark. The daily deletion of old copies works without this feature.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex and the async Azure Cosmos SDK, all in use already. Tests use pytest,
in-memory containers, stand-ins for models and runtime, and Playwright. Everything is in `code/management`.

`main` at `4b49b19` has #466. [#470](https://github.com/PerfectThymeTech/allegro/pull/470) isn't merged yet and
was read at `250b248`. `main` is merged before the first code change and before the last push. If #470 is on it
by then, its version of a shared file is kept and the edits below go beside it.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing app and containers. No Terraform and no new service.
- **II**: the server decides about role, owner, target and second run. Logs and audit records have codes only.
- **III**: the documents change in the same pull request.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they are
  marked so. Implementation waits for approval.
- **XVI**: shared parts are moved, not written again. No list of runs, no notification and no new rule.
- **XVII**: existing components, words beside every color, checked with axe and the keyboard.
- **XVIII**: no agent, judge or model changes.

## Design

### The mark

`Run` gets one field, `purpose`, with the values `quality` and `single`. It replaces the stored `quality: true`.
Runs without a purpose stay as they are. A stored `quality: true` is still read, as `purpose: quality`, and
`run.quality` stays as a read-only property, so the code that asks for it, also in #470, doesn't change. The
rules and queries are in [data-model.md](data-model.md).

### The engine

- `EvaluationRuns.start` takes the purpose instead of `quality`, and for a single run the place of the case.
  The case must be one of the text cases that `_cases` finds; anything else is refused.
- The store refuses a second open single run of the same person inside `start`, where it refuses a second
  long run today. Both read the counter first and write with its ETag, so two windows can't both start.
  The person is free again when the run has ended, also while scoring still goes on.
- Queue, permit, end of a run, deletion of the copy, scoring and audit records stay as they are.

### One part for both services

The new `services/run_target.py` gets what `QualityRuns` has today: `Target`, the choice between the draft and
the live version, the check with its refusals, the frozen copy, and "start, and delete the copy if the start
was refused". `QualityRuns` uses it and otherwise stays as it is.

### The single run

The new `services/single_runs.py` has `SingleRuns`. It is made for one request, one session and one case, and
has the calls that `state/run_view.py` already makes:

| Call | Does |
| --- | --- |
| `overview` | Editors only. The own draft, if there is one, and the live version; the editor's newest single run of this case and dataset version, going on or ended, with the answer; whether the draft has changed since; the tools that a run on the draft can't use |
| `start` | Checks the role, that this is still the latest version of the dataset, that the chosen target is the one that the editor saw, and that no other single run is open. Then freezes the draft, if one is chosen, and starts |
| `cancel`, `conversation` | Only for a single run of this person. Any other number is "not found" |

- The answer is `standing` of the one conversation from `run_summary`, once the run is scored. The states are in
  [data-model.md](data-model.md).
- Each refusal as `conflict` names its cause, so that the dialog can say if the case, the target or another
  single run is the reason. After it the dialog reads again and shows the target of now.
- The conversation comes from `conversation_of` in `services/run_reading.py`.

### The page

- **State**: the new `state/single_run.py` has `SingleRunState`, a page state with the shared `RunView`. So
  `state/datasets.py`, which #470 changes, stays as it is. In `state/run_view.py`, the part of
  `open_conversation` that reads is made callable for any conversation, because the dialog also shows a passed
  one. The page reads again only while the dialog is open and something can still change.
- **Late answers**: opening another case makes every earlier answer old, with the counter that `RunView` has
  for it. The refusal of a start or cancel that began for another case is dropped too.
- **Dialog**: `conversation_dialog` in `components/run_view.py` gets two optional places: one above the
  conversation for the choice, the state and the answer, and one beside **Close** for the button. The Quality
  page passes nothing and stays the same. **Cancel** opens the existing question.
- **Button**: in `pages/datasets.py`, beside the row of the case and not inside its summary, because a button
  inside a summary can't be used reliably with the keyboard. It isn't there for a tester, an audio case, an
  archived dataset, an older version, or without the evaluation setting.
- **Wiring**: `composition.py` sets `single_runs` beside `quality_runs`, and `page_registry.py` loads the state
  with the Datasets page.

## Page

Flow: Open a dataset → **Run this case** in the row of a case → the dialog names the case, "Draft R14" is chosen → **Run on Draft R14** → "Waiting" or "The case runs" → "Passed", with the conversation and each judge. Close it at any time and open it again from the same button: it shows the run or its result, and **Run again on Draft R14**. After an error the button is **Retry on Draft R14**.

Layout: The button is at the right end of the case row, visible while the row is closed. In the dialog, from top to bottom: title with the case name, the choice of the target or the name of the live version, notes (tools left out, a draft that has changed), the state or answer with target and time, the conversation, the results, and at the end **Cancel run** or the start button beside **Close**. At 320 px the button goes below the row, and everything in the dialog is in one column.

Reading order: Same as the layout. The answer comes before the conversation, and a refusal stands right above the button it belongs to.

Accessible use: Native buttons and the existing choice control. The name of the button includes the case. A changed state is announced politely. Start and cancel are one button that keeps the focus. The focus moves into the dialog, returns to it after the cancel question, and to the case button when it closes. Every answer is a word beside its color. Both themes, 320 px and the keyboard are covered by the journey.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| A single run counts as a Quality run | One field can't have both values. The Quality queries ask for their own mark, and a test compares the whole answer of the Quality page before and after a single run on both targets |
| Someone uses or sees another person's draft | The draft comes only from the session. Reading goes through the one check of #169, and `SingleRuns` only knows the person's own runs. Tests ask as another editor and as a tester |
| Two windows start at once | Decided by the store with the ETag of the counter |
| The move changes the Quality page | It is in the first task, and the tests of the Quality page stay unchanged |
| #470 changes the same files | Small edits beside its changes. `quality_result.py` and `state/datasets.py` aren't touched |
| A case fails once and passes once by chance | Same for every run. The dialog shows the reasons, and the gate only knows complete runs |

**Deferral, asked with the approval**: the independent security review of runs with a single case on a draft, and
the independent privacy review of their stored conversations, both to
[#273](https://github.com/PerfectThymeTech/allegro/issues/273), which @marvinbuss owns. He names the
reviewers; owning the issue isn't reviewing it. Until both are recorded there, nobody sets
`CALLER_EVALUATION_STORAGE` in an environment. Reviews of the pull request aren't deferred.

**Why it is inactive everywhere**: without the evaluation setting there is no service for single runs, so the
page has no button and nothing is read or stored. The live app also has no drafts yet.

## Project Structure

```text
code/management/management_app/
├── models/evaluation_runs.py             the mark
├── adapters/evaluation_run_store.py      queries, one open single run per person
├── services/evaluation_runs.py           purpose and one case at the start
├── services/run_target.py                new: target, check and copy, moved
├── services/quality_runs.py              uses it
├── services/single_runs.py               new: read, start and cancel a single run
├── state/run_view.py                     read any conversation, drop late refusals
├── state/single_run.py                   new: the dialog's state
├── components/run_view.py                two optional places in the dialog
├── components/single_run.py              new: button, choice, answer
├── pages/datasets.py                     button in the case row, dialog
└── page_registry.py, composition.py      wiring
docs/                                     architecture, management-frontend, security, testing
```

## Complexity Tracking

No violation to justify.
