# Implementation Plan: Console v2 Overview KPIs and time range

**Branch**: `copilot/add-console-overview-cards` | **Date**: 2026-12-26 | **Spec**: [#148](spec.md)

## Summary

Add a server-side reader that turns the existing conversation aggregates into the
figures of two cards, and show them on the Overview with one shared time range. The
reader checks the role on every call, reads each range at most once per 60 seconds
for all users, and hands only finished texts and a line to the browser.

Rationale: the aggregates already hold every number the cards need, so nothing new
is stored or exposed as an endpoint. Calculating on the server keeps the raw answer
with its communities and channels away from the browser; [rejected alternatives](research.md).

## Technical Context

Existing Python management app with Reflex, pytest and Playwright. No new
dependency, setting, endpoint, storage or Terraform. The runtime and its contract
stay as they are.

Flow: open `/` → the cards load the selected range, apart from the live revision and
Service health → a visible page refreshes when the kept result is 60 seconds old, and at
once when it becomes visible with older figures → choosing another range clears the
cards and reads it → on failure **Retry** reads again.

Layout: the range sits in the page header's actions, on the right. The two cards
take one column each in the four-column grid, before Service health. Live now (#147)
goes to their left once it exists. The grid's own breakpoints apply on narrow screens.

Reading order: header, range, then for each card label, value and change; then
Service health. The line is an image after the change. Its text says the first, last,
lowest and highest interval in one short sentence, because the change doesn't say how
the period itself went.

Accessible use: the range is a group of native buttons with a pressed state. After a
range change or **Retry** a polite status says both results; the automatic refresh
says nothing and moves no focus. Failure is an alert, and **Retry** moves focus to
its card. Up and down are arrows and words, never only a color.

Checks: unit tests for the periods around midnight UTC, both calculations with zero
and missing values, refused answers, the shared read and the roles; state tests for a
late result and an unknown range; one keyboard browser journey in both themes. See
[validation](quickstart.md).

## Decisions left to the plan

- **Incomplete answers.** If the contract returns other intervals than the period
  has, counts that don't add up, or `potentiallyIncomplete`, both cards say "Metrics
  unavailable". Without evidence filters the contract promises exact counts, so this
  means something is wrong, and a lower number would look like a real one.
- **At most one read.** Pages that ask at the same moment wait for the same read. Only
  a success is kept. After a failure the next request reads again, so **Retry** works.
  Different ranges are read one after the other, because the runtime serves four record
  reads at once for everyone and refuses the rest. The cards use at most two of them.
- **Refresh by age.** The reader returns how long a result stays valid, and the page
  refreshes then. A fixed timer could just miss the end of the 60 seconds and wait
  another 60, which breaks SC-002.
- **Just after midnight UTC** the cards can show the day before for up to about a
  minute, because the issue keeps each result for 60 seconds. This is
  [accepted](https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8089426582).
- **Records are kept at least 14 days.** The 7-day comparison looks back that far. The
  defaults (90 and 30 days) cover it; the [record runbook](../../docs/runbooks/conversation-records.md)
  says so for anyone who shortens them.
- **One range.** `OverviewKpiState.range` is the only place that holds the selection.
  #149 and #161 read it and add their own figures.
- **Small layout details** follow the issue's second image and the v2 components.

## Access change

Impact: in the v2 shell, editors and testers can see how many conversations took
place and what share was resolved. No role, endpoint or contract changes. Content,
identifiers and counts per community, channel or outcome stay on the server.

Rollout: the change ships with the v2 shell, which is off by default everywhere.
Nothing here turns it on. The legacy shell gets neither the reader nor the cards.

Success and failure checks: both roles get the figures; a session with neither role
is refused, also when a result is kept; an unknown range is refused before any read;
a failed, late or incomplete read never shows as zero or under another range.

Recovery: turn the v2 shell off, or revert the commit. Nothing is stored, so there is
no data to restore. If only the reads cause trouble, the cards say "Metrics
unavailable" and the rest of the Overview works.

Evidence: {"track": "high-risk", "reason": "interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Threats, failures and cost

| Risk | Control |
| --- | --- |
| A user without a role gets a kept result | The role check runs before the kept result is looked up, on every call |
| The browser sends another range | Only the three keys are accepted; the server sets the period, never the browser |
| Figures reveal more than intended | Only the texts and the line in [data-model.md](data-model.md) enter the page state |
| Many pages overload the runtime | One shared read per range and one range at a time; at most two requests at once, and six per minute while reads succeed |
| The runtime is slow or down | Each request ends after 5 seconds; both cards offer **Retry** and nothing else waits |
| Logs reveal usage | The event has a fixed range, outcome and duration band; counts are never logged |

There is no new Azure resource and no model call, so no added cost beyond these reads.

## Constitution Check

Passes before and after design, with one deferral that needs approval:

- **Disabled increment exception (X).** Testers and editors newly see these figures,
  so the access design needs an independent security review. It is deferred to the
  activation issue #297, owner @marvinbuss, and is due before Console v2 is switched
  on or any affected live operation, whichever comes first. The increment stays
  inactive because the cards and the reader exist only when `registry.v2` is true.
  Undo it by reverting the commit. Proof before merge: the legacy shell composes no
  reader, and the [existing tests](quickstart.md) that keep v2 off by default pass unchanged.
- The role is checked on the server for every read, and least data leaves it (II).
  Docs change with the code (III). The log event uses the shared schema (VII). Tests
  come first (IX), approval precedes code (XI), nothing new is stored or served
  (XVI), and the journey meets WCAG 2.2 AA in both themes (XVII).

## Project Structure

All paths are under `code/management/` unless they start with `docs/`.

- `management_app/services/overview_kpis.py` (new): periods, calculation and the
  shared, role-checked reader.
- `management_app/state/overview_kpis.py` (new): the range and the shown figures.
- `management_app/components/overview_kpis.py` (new): both cards, the range control
  and the refresh timer.
- `management_app/components/display.py`: `KpiDelta` gets a neutral judgement and "no
  change", and `kpi_card` a full-width line below the change. Existing calls render
  as before.
- `management_app/components/charts.py`: `sparkline` also draws a line that the server
  calculated, at full width.
- `management_app/components/configuration_graph.py`: `Interval` gets an option to
  tick only while the page is visible, and at once when an overdue page becomes visible.
- `management_app/state/overview.py`: the role check becomes callable by the new reader.
- `management_app/pages/overview.py`: place the range and the cards, a few lines.
- `management_app/composition.py`: build the reader for v2, together with the reader
  itself, because CI refuses a module that nothing imports.
- `tests/editor_app.py`: a reader over controlled aggregate answers that tests can delay
  and fail, because the browser fixture has no conversation records.
- `management_app/observability.py`: one closed event, `overview.kpis`.
- `docs/management-frontend.md`, `docs/security.md`, `docs/testing.md`,
  `docs/runbooks/monitoring.md` and `docs/runbooks/conversation-records.md`: the cards
  and their ranges, the threat, the tests, the event and the 14 days.

Live now (#147) edits `pages/overview.py`, `state/overview.py`, `composition.py`,
`observability.py` and `tests/editor_app.py` in parallel, so the edits there stay small.
Merge `main` before the first code change and before the last push. If Live now has
already made the role check public, the reader uses that one.
