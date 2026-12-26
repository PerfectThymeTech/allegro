# Implementation Plan: Console v2 · Datasets: coverage

**Branch**: `copilot/feature-console-v2-datasets-coverage` | **Date**: 2026-12-26 | [Spec #144](spec.md)

## Summary

Add a Coverage card to the existing Datasets page and suggestions to its scenario
field. One new read returns the scenarios of the latest versions; the page's state
counts them. See [decisions](research.md), [data](data-model.md) and
[validation](quickstart.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

## Technical Context

Existing Python 3.15 and Reflex 0.11 management application on the existing Azure
Container Apps host. Datasets stay in the Cosmos containers of #119. No new
dependency, endpoint, setting, index, stored field or resource.

Rationale: The list that the page reads has no scenarios, so something more must be
read. One query for all datasets is the smallest addition that never loads case text
into the application. Reading each version, storing counts and a second heatmap were
rejected ([decisions](research.md)).

## Reads

The service allows at most 100 datasets.

| | Reads with 100 datasets |
| --- | --- |
| The page's list | 1 query, as today |
| Coverage and suggestions | 1 more query, never one per dataset |

- The answer normally fits in one page of results. It needs more only when the scenarios
  exceed Cosmos's response size of about 4 MB: for example, the maximum of 20,000 cases,
  each with a scenario of 200 characters.
- The query runs after the list on opening, and after a change only if the latest versions
  differ. The source filter reads nothing. Without cases there is no query.
- It runs in the background with the store's existing limit of 2 seconds. A slower or
  failed read shows **Retry** in the card. The table and details don't wait for it.
- Cosmos still loads whole versions to pick out the scenarios. The cost in request
  units isn't measured. At the extreme of 100 versions of 1 MB, the read may reach the
  limit, and the card then shows its error.

## Design

Flow: Open Datasets → the table appears → the card loads and shows the number of gaps,
the grid and the sentence. **Add case** → type a scenario → pick a suggestion or keep the
new name → **Save** → the card loads again and shows the new numbers.

Layout: The page's grid gets a third part. On a wide screen the table is top left, the
card below it, and the details on the right beside both. At 1180 px and below everything is
in one column. The grid scrolls sideways inside the card at 320 px.

Reading order: Table, details, Coverage, on every width. In the card: title and number
of gaps, grid, how many more scenarios there are, sentence.

Accessible use: The grid is the heatmap's existing table with row and column headers and
a keyboard-scrollable region. A gap has a dashed border, the number 0 and the name "No
cases yet", so it doesn't depend on color. The scenario field is a native text field with
a list of suggestions, its own label, and its error attached. Loading is a status and a
failure an alert, as in the other cards.

1. `adapters/evaluation_store.py` and `services/evaluation.py`: one read of the
   [scenarios](data-model.md#read) for the versions that the page lists, for readers only.
2. `state/datasets_coverage.py` (new): counting, the sentence, the spelling, suggestions and
   the background read, as a Reflex state mixin that `DatasetsState` inherits. A mixin
   shares the list and the form without a second copy or a circular import.
3. `components/charts.py`: `heatmap` also accepts live rows and counts. Fixed values keep
   producing the same output.
4. `components/datasets_coverage.py` (new): the card and the scenario field.
5. `state/datasets.py` and `pages/datasets.py`: a few lines each to inherit the mixin, start
   the read after `load`, `save` and `close_dialog`, use the known spelling in the draft, and
   place the card and the field. #145 and #318 change the same page.
6. Docs: `management-frontend.md`, `configuration-guide.md` and `testing.md`. No diagram.

A late answer never replaces a newer one. If a listed version is missing from the answer,
the read fails as a whole, so the card never shows partial numbers. Merge `main` before the
first code change and before the last push.

Checks: `pytest` for the state, store, service and heatmap against the existing test
doubles; the existing Playwright journey, extended, with its axe and contrast checks; Ruff,
mypy and docs checks through `ci.py quick` and `ci.py check`; CI runs the full suites.

## Constitution Check

Before and after design: no violations. The read uses the existing session, role check,
service identity and store (I, II, IV, V), selects no case text and logs no scenario
(II, VII). Reads are bounded and in the background (V). No infrastructure change (VIII).
Tests come first (IX), docs change with the code (III), and the card meets WCAG 2.2 AA
(XVII). The new modules follow the issue's request for own files, and nothing generic is
added (XVI). No environment sets the evaluation setting, so merging activates nothing (X);
the existing tests in [quickstart](quickstart.md#stays-off) prove it before merge.
A person approves before code (XI).
