# Implementation Plan: Say calmly that conversation records are switched off

**Branch**: `copilot/bug-fix-overview-errors` | **Date**: 2026-12-28 | **Spec**: [#500](spec.md)

## Summary

The runtime gets its own error code for "no record store". The console passes it on, and
Overview and Conversations show the empty state of Quality instead of errors. Insights
treats a possibly incomplete page as a failure. See [decisions](research.md),
[contract](contracts/records-off.md), [data](data-model.md) and
[how to verify](quickstart.md).

Rationale: Only the runtime knows whether records are off or broken, so it has to say it. The status stays 503, so an older console isn't affected. Everything else exists already: the empty state, the refresh timers and the failure of insights. No new setting, route or stored field is needed.

Checks: Tests for the code, the client, both pages and the insights fail without the change and pass with it. The tests for unreadable records pass unedited. Both pages are checked in a browser in both themes and at 320 px. `ci.py check` passes, and CI runs the complete suite. See [quickstart](quickstart.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction, interface","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15; FastAPI in `code/backend`, Reflex in `code/management`; pytest and
Playwright. No new dependency, setting, route, stored field, permission or log event.

## Design

Flow: The page reads as today. If the answer says that records are off, the empty state takes the place of everything that needs records. The timers of the Overview go on, so its cards return within about a minute after records are switched on. Conversations reads again when it is opened. Any other failure shows today's error with **Retry**.

Layout: On the Overview, one card with the empty state spans the full width of the grid, above Service health, Release and Needs attention. The time range in the header goes. On Conversations, one card with the empty state follows the header, which has no export button.

Reading order: Header, empty state, then on the Overview the three other cards in today's order.

Accessible use: The empty state is a named group, as on Quality. A status element that is always on the page says its title once when it appears. If the focus is on a control that goes, it first moves to the content area, which stays. No information depends on color.

### Runtime (`code/backend/src/caller_runtime/`)

1. **Code (FR-001)**, `api/records.py`: `repository is None` answers
   `503 records_off`. Busy reads and every other failure keep `records_unavailable`. The
   check stays after identity, roles and input, and still logs nothing.
2. **Contract**: `code/contracts/conversation-records.openapi.json` becomes the
   [1.2.0 copy](contracts/conversation-records.openapi.json) of this feature.
   `code/backend/tests/contract/test_record_schema.py` and `code/contracts/README.md`
   point to it.

### Console (`code/management/management_app/`)

3. **Client**, `adapters/record_client.py`: `_checked` accepts exactly the two codes for
   status 503 and raises `RecordReadError` with the one it got. Any other body stays
   `records_unavailable`.
4. **Insights (FR-006)**, `services/conversation_insights.py`: `_talks` raises
   `InsightsUnavailable` when a page is `potentiallyIncomplete`. The existing path for
   failures then shows the error and keeps nothing.
5. **Live conversations (FR-002, FR-003)**, `state/live_now.py`: `LiveNow` gets `off`.
   `LiveNowServices` sets it for `records_off`, drops its kept values and clears it with
   any other result.
6. **Figures (FR-002, FR-003)**, `services/overview_kpis.py` and
   `state/overview_kpis.py`: a subclass `KpisOff` of `KpisUnavailable` is raised if either
   request answers `records_off`, also from inside the exception group, and the kept
   figures of all ranges are dropped. The page state gets `off`, which only a new answer
   changes, and says the title in the existing announcement.
7. **Overview**, `pages/overview.py` and `components/overview_kpis.py`: if either `off` is
   set, the empty state replaces `live_now`, `overview_kpis`, `overview_traffic` and
   `audible_latency`, and the time range is hidden. Its announcement and its timer stay
   on the page.
8. **Conversations (FR-004)**, `state/conversations.py` and `pages/conversations.py`:
   reading the rows, the number or more rows sets `off` for `records_off`; any other
   result of the rows clears it. The outer part of the page, which starts the reads,
   stays. The rest gives way to the empty state.

Texts: "Conversation figures aren't set up here" on the Overview, "Conversations aren't set
up here" on Conversations, and on both "This environment doesn't record conversations. Ask
the people who run it."

Telemetry stays as it is: these reads still count as failures, as they do today with
records off.

### Documentation

`docs/conversation-endpoints.md` (version, codes and sequence diagram),
`docs/management-frontend.md` (states of both pages and insights),
`docs/runbooks/conversation-records.md` (switching off) and `docs/runbooks/monitoring.md`
(what the failures mean).

## Constitution Check

Before and after design: no violation. Identity, roles and input are checked before the
new code (I, II, IV, V), and nothing new is logged (VII). Failing tests come first (IX),
the documentation with its diagram changes with the code (III), and nothing is added
without a use here (XVI). The empty state is announced and keeps the focus (XVII). Other
features' directories and shared assets stay unedited (XIII). A person approves before
code (XI).
