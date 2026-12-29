# Implementation Plan: Console v2 · Quality: response time and trend

**Branch**: `copilot/feature-console-v2-response-time` | **Date**: 2026-12-29 | **Spec**: [spec.md](spec.md)

## Summary

When all results of a finished run exist, the management app calculates three numbers and stores them
with the run: the pass rate, the response time and the number of voice turns. The Quality page shows the
response time beside that of the live version, says the differences in words, and draws a small line of
the last eight finished runs for both numbers. See [decisions](research.md), [data](data-model.md) and
[checks](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged, interaction, data", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "integrity", "transition", "tasks", "current scope"]}

Rationale: Standard, because the page shows more and a finished run keeps one more optional object. There is no new setting, route, container, index, role, dependency or Terraform. Only the management app changes.

Checks: the targeted tests in [quickstart.md](quickstart.md) for the calculation, missing numbers, nothing to compare with and too few voice turns, then `ci.py check` after each task, and the required CI jobs, which run everything once the pull request is ready. `ci.py quick` is left out, as the [maintainer asked](https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8173628519).

## Technical Context

Python, Pydantic and Reflex in `code/management`, all in use already. Tests use pytest, in-memory
containers and the made-up Quality page of the browser tests. A run has at most 20 calls, and the page
makes two more small reads when it opens.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing app and containers. No Terraform and no new service.
- **II**: the server decides whose runs are in a line. Logs get no new field.
- **III**: the documents change in the same pull request.
- **IX**: tests come first in each task, for what can break.
- **X**: Standard; no Enhanced risk applies.
- **XI**: Copilot decided Q1, Q2 and the approval under the maintainer's standing instruction, and they are
  marked so.
- **XVI**: the line, the words for a difference, the seconds and the limit of 20 turns are shared, not
  written again.
- **XVII**: existing components, words beside every color, checked with axe and the keyboard.
- **XVIII**: no agent, judge or model changes. The number describes calls that exist already.

## Design

### Wait of a turn

The new module `services/turn_waits.py` has one function: from the stored parts of a call to the waits of
its turns in milliseconds. It knows nothing about runs, so the check for turn-taking (#155) can use it too.

- A turn has the caller's parts and the agent's parts with the same number. Turn 0 is the greeting.
- The wait runs from when the caller's last part stopped until the agent's first part started.
- A turn counts only if both exist and the agent starts after the caller has stopped. A caller who cuts in
  later has still waited.
- A call stores only parts with understood words. Sound without words has no stored times, so a turn whose
  first answer had none counts with the next part, or not at all. The issue decided on the stored times, so
  this stays as it is, for the draft and the live version alike, and the documentation says it.

### Numbers of a run

`services/run_figures.py` calculates the object that is stored ([data-model.md](data-model.md)):

- **Pass rate**: the whole percentage, rounded down, that the page shows. It comes from the same summary, so
  it follows the rule of #529 as soon as that is in `main`.
- **Voice turns**: how many turns count, over the finished calls. Calls that end as errors are left out.
- **Response time**: the 95th percentile by nearest rank, with at least 20 voice turns (`MIN_TURNS`).

`JudgingTask` does this once, for finished Quality runs, just before it stores that a run is scored. Both are
one write. The page treats a run as scored only after this write, so it never sees a scored new run without
its numbers. If two instances score the same run during a deployment, the first write stays: a run that is
already scored isn't changed again.

### Lines

`adapters/evaluation_run_store.py` gets one more query of the kind that already finds the newest run of a
dataset: one partition, newest number first, no index. For each of the two numbers it reads the last eight
**values** of finished Quality runs that have it, up to the run on the page. It never reads a run, a result
or a conversation. The condition for who may read a run is the one of today: published versions, and drafts
of the reader. For the live version, the reader is left empty, so only published versions are found. No
second kind of query is needed.

### Reading the page

- `Latest` in `services/run_reading.py` also carries the stored numbers, for the shown run and the live run.
- `services/quality_runs.py` reads the lines beside the comparison, for a finished run that is scored. It keeps
  them while the page shows the same result.

## Interaction

Flow: the person opens Quality or chooses the draft or the live version, and reads the numbers and the explanation of **Response time**. Nothing in the numbers can be operated, and nothing new loads by itself.

Layout: the list of numbers stays. **Response time** follows **Pass rate**, and the response time of the live version follows its pass rate. The words for the difference stand beside the draft's value, and the small line stands below it. The explanation follows as small, muted text below the response time. At 320 px the parts of a value wrap, and nothing scrolls sideways.

Reading order: pass rate with difference and line, response time with difference, line and explanation, judges below their threshold, last run, then the live version's pass rate, response time and last run.

Accessible use: the explanation is plain text, always visible and part of the value for screen readers. The [maintainer chose it](https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8173628519) over a tooltip, because the existing one closes when the page scrolls to the focus and has no setting against that. The difference has an arrow, the amount and "better" or "worse", read as "higher" or "lower". Each line has its first, last, lowest and highest value as text. Color is never the only sign, in both themes.

### Texts

| Case | Text |
| --- | --- |
| Explanation | From the end of the caller's turn until the agent is heard: 95 % of the voice turns are faster. A turn counts if the agent answers after the caller has stopped; calls that end as errors don't count. |
| Fewer than 20 voice turns | Too few voice turns |
| Calls, but no stored numbers | Not measured |
| Live run without calls | No calls |
| Both values look the same | No change |

A run without calls has no **Response time**, and then the live version's isn't shown either.

## Failure behavior

| What happens | What the page and the app do |
| --- | --- |
| The lines can't be read, or not within five seconds | The numbers stay, without lines. The next refresh tries again |
| A stored part, judge or dataset of the run is damaged | The run is scored as today, without the numbers. It is left out of the lines and says "Not measured" |
| The storage doesn't answer while the numbers are calculated | It is tried again, like every step of judging |
| The app stops before the write | The next start calculates them again and stores them once |

## Recovery

Deploy the management image from before. **An older image can't read a run that has the new object**, because
stored records are strict. For a draft or version whose newest run has it, the Quality page and the Quality
step of a release then say that the storage can't be reached, until the newer image is back or another run
without it is the newest. The list of runs still works, because it doesn't read the object. Runs expire after
30 days. For a small error, a corrected newer image is the better way. Nothing is migrated or deleted.

## Project Structure

```text
code/management/management_app/
├── models/evaluation_runs.py         # the optional object
├── services/turn_waits.py            # new: the wait of a turn
├── services/run_figures.py           # new: the numbers of a run
├── services/judging.py               # stores them with the end of scoring
├── adapters/evaluation_run_store.py  # the values for a line
├── services/run_reading.py, services/quality_runs.py
├── state/quality.py                  # texts, differences and lines
└── components/quality.py             # the list of numbers
docs/  management-frontend.md, architecture.md, runbooks/evaluation.md
```

## Complexity Tracking

No violation to justify.
