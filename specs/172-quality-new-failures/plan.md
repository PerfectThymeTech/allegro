# Implementation Plan: Console v2 · Quality: what got worse in your draft

**Branch**: `copilot/feature-console-v2-quality-update` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

The Quality page reads one more stored run, the newest finished one of the live version, beside the result of the
draft. One function without side effects gives each failed conversation its label. The page gets the choice
between draft and live version that **Run this case** has, and the dialog gets the expected outcome and a link.

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

Rationale: Standard, because the page gets new behavior and a new control, but reads only what the same people can read today. No role, route, container, setting, dependency or Terraform changes, nothing new is stored, and the runtime stays as it is.

Checks: the targeted tests in [quickstart.md](quickstart.md): one table for the comparison, the live run that is missing, damaged, not scored or cancelled, a start on the live version with a draft, and the order; then `ci.py check`, one keyboard journey in both themes and the required CI jobs.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex and the async Azure Cosmos SDK, all in use already. Tests use pytest,
in-memory containers, stand-ins for models and runtime, and Playwright. Everything is in `code/management`.

`main` at `fb88d14` has #470. [#471](https://github.com/PerfectThymeTech/allegro/pull/471) is in the merge queue
and was read at `0b70d1e`. Its shared parts (`services/run_target.py`, `state/single_run.py`) are needed. Before
the first code change `main` is merged. If #471 isn't on it by then, its branch
`copilot/feature-console-v2-run-single-case` is merged instead, never a commit of the merge queue.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing app and containers. No Terraform and no new service.
- **II**: the browser sends only the wish for the draft or the live version. The server finds the target and
  checks role and target. Logs and audit records have codes only.
- **III**: the documents change in the same pull request.
- **IX**: tests come first in each task, for what can break.
- **X**: Standard; no Enhanced risk applies.
- **XI**: Copilot decided Q1 under the maintainer's standing instruction, and it is marked so. Implementation
  waits for approval.
- **XVI**: the control, the names and the rule for "passed" are shared, not written again.
- **XVII**: existing components, words beside every color, checked with axe and the keyboard.
- **XVIII**: no agent, judge or model changes.

## Design

### The comparison

The new `services/quality_comparison.py` has `compare`. Its input is the draft's run with its summary and the live
run with its stored results. Its output is one label for each failed position: `new`, `not_compared` or `also_live`.
The rules are in [data-model.md](data-model.md). What passed there comes from `passes` in
`services/run_summary.py`. `ConversationSummary` also carries the ID and the version of the judge that the row
names, so that only this judge's result is compared.

### Reading the live run

- `adapters/evaluation_run_store.py` gets one query for the newest finished Quality run of a revision.
  `REVISION_RUN`, which the release check uses, stays as it is.
- `QualityRuns.overview` reads the live side only if it shows a draft whose run has ended with a result that the
  page lists, also while its scores still come in (Q4). It is read beside the numbers of the next run (Q6) and kept as long
  as the draft's run and the live version are the same and the live run is fully scored. Otherwise the next update
  of the page looks again. The labels are worked out at each reading, because scoring of the draft can go on.
- For that, the overview gets its whole previous answer as `known`, not only the latest result.
  `RunView` has one small method for what it passes, which the Quality page overrides.
- What is kept has no reasons of the judges (Q5).
- Reading the live side has its own limit of 5 seconds. Every failure counts as "no run to compare with", so the
  rest of the page works.
- `follows` stays true while the live run is being scored.

### The choice

- `QualityRuns` gets the wish, `draft` or `live`, when it is made for a request. The default is `draft`, which is
  today's behavior. `overview` answers with the draft, if there is one, and the live version. It shows the draft
  unless the wish is `live` or there is no draft.
- `start` takes the target that the editor confirmed and compares it with the draft or the live version of now,
  whichever kind it is. A difference, also a draft that is gone, is a conflict, as today. A run on the live version
  makes no copy.
- The control of `components/single_run.py` moves to `components/run_view.py`, and the names of the two choices
  into one helper in `state/quality.py`. Both dialogs and pages use them.
- Choosing hides the shown result, marks the page as busy and reads the other one. A late answer for the earlier
  choice is dropped with `_visit`, which exists for this. If the reading fails, the page says so, and the choice
  goes back to the result that it had. So a result never shows under the other name. The control stays in the page
  and keeps the focus.
- The choice isn't there without a draft or while a run goes on, and it does nothing while a start or cancel is
  under way. `load` sets it back to the draft.

### The list and the numbers

- `failure_rows` takes the labels as an optional argument. With them it sorts by label and keeps today's order
  within each. Then the limit of three applies, so the short list shows new failures first. Without labels the
  rows are exactly today's.
- The shared row shows a label only if it has one, so the Simulated callers page and single runs don't change.
- The numbers at the top get the pass rate of the live version and the time of its run, with today's rounding, as
  soon as the draft has its own numbers.
- The sentence is above the list. Without a run: "To see what is new, choose Live R13 and run all once." While
  the live run is being scored: "The comparison with Live R13 follows when its run is scored."

### The dialog

`conversation_of` has read the case already. `CallerConversation` also returns the expected outcome, the expected
agent, the ID of the dataset and the ID of the caller. Only the Quality page shows them, in the place above the
conversation that the shared dialog has. The links are `/datasets?dataset=<id>` and `/callers?caller=<id>`, which
both pages read today.

## Interaction

Flow: the page opens with the draft's result, and new failures come first. Without a live run, the editor reads the sentence, chooses the live version, runs everything, waits, and chooses the draft again to see the labels. A failure opens in the dialog, and the link there goes to its dataset or caller.

Layout: the choice is above the run button in the first card. The live numbers follow the draft's in the same list of facts. The sentence is above the failed conversations. The label is at the end of the first line of a row and wraps below the name on a narrow screen. In the dialog, the expected outcome and the link are above the conversation.

Reading order: title and answer, numbers of the draft, numbers of the live version, the choice, the run button, the two sources, the sentence, then the failed conversations. A row reads name, label, judge and reason.

Accessible use: the choice is the existing segmented control with a name, and works with the arrow keys. The label is text inside the row's button, so it belongs to its name. The focus stays on the choice while the other result is read. Links are normal links. Everything works at 320 px and in both themes without relying on color.

## Failure behavior

| What happens | What the editor sees |
| --- | --- |
| No finished live run, or it can't be read in time or is damaged | Today's list and the sentence that says how to get the comparison |
| The live run is still being scored | Today's list and the sentence that the comparison follows |
| The newest live run was cancelled or stopped | The comparison with the newest finished one before it |
| Another version goes live | The labels go, and the sentence names the new version |
| The draft is gone while the page is open | The live version without a choice, as today |
| The other result can't be read after a choice | The choice goes back, and the page says that reading failed |
| The target changes between the choice and the start | Nothing starts, and the refusal of today |

Recovery: revert the change. Nothing is stored, so there is nothing to clean up.

## Project Structure

```text
code/management/
├── management_app/
│   ├── adapters/evaluation_run_store.py    # the newest finished run of a revision
│   ├── services/quality_comparison.py      # new: compare and the live side
│   ├── services/run_summary.py             # the judge's ID and version of a failure
│   ├── services/quality_runs.py            # the wish, both targets, the comparison
│   ├── services/run_target.py              # drops `chosen` if nobody uses it any more
│   ├── services/run_reading.py             # what was expected, and the IDs for the links
│   ├── state/{quality,run_view,single_run}.py
│   └── components/{quality,run_view,single_run}.py
└── tests/
    ├── unit/test_quality_comparison.py     # new: the table
    ├── unit/test_quality_state.py          # new: choice, order and sentence
    ├── integration/{test_quality_runs,test_single_runs}.py
    ├── browser/test_quality.py
    └── {editor_app,evaluation_double}.py
docs/{management-frontend,architecture,testing}.md
```

## Complexity Tracking

No violation to justify.
