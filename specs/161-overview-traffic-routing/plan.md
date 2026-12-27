# Implementation Plan: Console v2 Overview traffic and routing

**Branch**: `copilot/feature-console-v2-overview-traffic-metrics` | **Date**: 2026-12-27 | **Spec**: [#161](spec.md)

## Summary

Calculate two more cards from the answer that the cards of #148 already read, and show
them in the second row of the Overview. All four cards load, refresh and retry as one.

Rationale: the answer already holds every number, so no read, endpoint or setting is
added. Calculating on the server keeps community identifiers away from the browser, and
one shared load keeps the cards consistent; [rejected alternatives](research.md).

## Technical Context

Existing Python management app with Reflex, pytest and Playwright. No new dependency,
setting, endpoint, storage or Terraform. The runtime and its contract stay as they are.

Flow: open `/`, choose a range, or reach the refresh time → `OverviewKpiState` reads the
range once → the figures of #148 show → the server looks up the community names, checks
the role again and shows both new cards → **Retry** on any of the four cards loads all four.

Layout: the chart takes two columns and the list one, after the two cards of #148 and
before Service health. The fourth column of that row stays free for #149. The grid's own
breakpoints apply on narrow screens.

Reading order: title, subtitle and legend, then the chart as one image with its summary,
then "Show data" with the table. In the list: title, subtitle, the rows from top to bottom,
the note.

Accessible use: "Show data" is the native disclosure of `stacked_area` and stays open during
a refresh. After a range change or **Retry** a polite status names the peak and the first
row; the automatic refresh says nothing and moves no focus. Failure is an alert, and
**Retry** moves focus to its card. The legend, the dashed line for text, the table and the
percentages say in words and shapes what the colors show.

Checks: unit tests for the points, shares and names, state tests for late results and a
lost role, and the existing keyboard journey of #148 in both themes, extended. See
[validation](quickstart.md).

## Reads per visit

| Read | Today | With this change |
| --- | --- | --- |
| Conversation totals from the runtime, per range | 2 (the period and the one before). None while a result is kept, which is 60 seconds and for all users. A failure isn't kept, so each further load after one makes 2 again | The same 2, for all four cards |
| Published revision for the names | None for these cards | 1 per load or refresh of a page, none when no community received a conversation |

Header, Live now and Service health keep their own reads. While the page stays open and
visible, one refresh per minute repeats the table above.

## Decisions left to the plan

- **One load for four cards.** `OverviewKpiState` stays the only place that reads. A
  separate load for the new cards would read a second time after each failure, because
  failures aren't kept, and could show another result than the cards of #148.
- **Incomplete answers.** The reader of #148 already refuses them, so all four cards say
  that they are unavailable. The new calculation also refuses an interval whose voice and
  text don't add up to its total, but only for the two new cards. #121 must decide how a
  conversation with two channels counts before it can occur.
- **Names fail alone.** If the published revision can't be read, only **Where calls go** is
  unavailable. The chart waits for the lookup, at most 5 seconds.
- **Lock, look up, check, write.** The load takes the other state under the page's lock,
  releases the lock for the lookup so that the range can still change, and takes it again to
  write. Under that lock it first checks that it is still the newest load, then the role, and
  only then writes, also when the lookup failed. Without the role both new cards are empty.
- **Only the newest load writes the new cards.** Each load gets a number. Comparing the range
  alone would let a slow lookup overwrite a newer result after a change there and back, or
  after an overlapping refresh.
- **Values carry their range.** The new cards show values only while the range they belong
  to is selected, so an old value can't appear under a new label even for a moment.
- **The last tick** shows the start of the last interval, not "now" as in the image, so that
  chart, peak and table name the same times.
- **Handed back to routing** counts in both rows ([Q1](spec.md#clarifications)). The guide
  says so in one sentence.

## Access change

Impact: in the v2 shell, editors and testers can see conversations per interval and
channel, and the share of each published community. No role, endpoint or contract
changes. Identifiers, the counts behind the shares and the names of removed communities
stay on the server.

Rollout: the change ships with the v2 shell, which is off by default everywhere. Nothing
here turns it on. The legacy shell gets neither the calculation nor the cards.

Success and failure checks: both roles get the cards; a session without a role, or one
that loses it during the lookup, gets no value; a failed, late or incomplete read never
shows as zero or under another range; no identifier enters the page state.

Recovery: turn the v2 shell off, or revert the commits. Nothing is stored, so there is no
data to restore. If only the new cards cause trouble, removing them from
`pages/overview.py` leaves the cards of #148 as they are.

Evidence: {"track": "high-risk", "reason": "interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Threats, failures and cost

| Risk | Control |
| --- | --- |
| A user without a role gets values | The role is checked before the read and again right before the values are written, whether the lookup worked or not; a refusal leaves both cards empty |
| A community that was removed becomes visible | Only names of the published revision are used; everything else is "Other communities" |
| Identifiers or raw counts reach the browser | Only the texts and numbers in [data-model.md](data-model.md) enter the page state |
| More load on the runtime | No additional read of the runtime, also after a failure |
| Logs reveal usage | The event has a fixed range, outcome and duration band |

There is no new Azure resource and no model call. The added cost is one lookup of the
published revision per page and minute.

## Constitution Check

Passes before and after design, with one deferral that needs approval:

- **Disabled increment exception (X).** Testers and editors newly see traffic per channel
  and shares per community, so the access design needs an independent security review. It
  is deferred to the activation issue #297, owner @marvinbuss, and is due before Console v2
  is switched on or any affected live operation, whichever comes first. The increment stays
  inactive because the cards and their service exist only when `registry.v2` is true. Undo
  it by reverting the commits. Proof before merge: the legacy shell composes no service, and
  the [existing tests](quickstart.md) that keep v2 off by default pass unchanged.
- The role is checked on the server for every read, and least data leaves it (II). Docs
  change with the code (III). The log event uses the shared schema (VII). Tests come first
  (IX), approval precedes code (XI), nothing new is stored or served (XVI), and the journey
  meets WCAG 2.2 AA in both themes (XVII).

## Project Structure

All paths are under `code/management/` unless they start with `docs/`.

- `management_app/services/area_points.py` (new): the scale, points, ticks and peak of a
  stacked chart, moved out of `components/charts.py` so that the server and static charts
  share one calculation.
- `management_app/services/overview_traffic.py` (new): the chart, the shares and the names,
  behind the role check.
- `management_app/state/overview_traffic.py` (new): what both cards show, and for which range.
- `management_app/components/overview_traffic.py` (new): both cards.
- `management_app/components/charts.py`: `stacked_area` draws from `area_points`. A new
  `area_plot` draws the same chart and table from page state, without the card around it,
  and `percentage_bars` accepts rows from page state. Existing calls render as before.
- `management_app/services/overview_kpis.py`: `read` also returns the accepted answer of the
  current period, kept in memory with the figures.
- `management_app/state/overview_kpis.py`: hands that answer, or the failure, to the new state.
- `management_app/pages/overview.py`: place the two cards, two lines.
- `management_app/composition.py`: build the service for v2.
- `management_app/observability.py`: one closed event, `overview.traffic`.
- `tests/editor_app.py`: channels, communities and a fault for the names in the controlled
  answers.
- `docs/management-frontend.md`, `docs/security.md`, `docs/testing.md` and
  `docs/runbooks/monitoring.md`: the cards, the threat, the tests and the event.

#149 and #173 edit `pages/overview.py` too, so the edit there stays at two lines. Merge
`main` before the first code change and before the last push.
