# Implementation Plan: Console v2 Conversations - list

**Branch**: `copilot/feature-console-v2-conversations-list` | **Date**: 2026-12-26 | **Spec**: [#133](spec.md)

## Summary

A new page and a new state module read the conversation records through the client
from #118 and show them as one filtered table. A small service in the state module
checks the role, reads, looks up names and returns only what the table needs.

Rationale: the runtime already filters, orders and pages, so the page adds no
endpoint, storage, setting, Terraform or dependency. Reading in the page's server
state keeps ids and the continuation token away from the browser;
[rejected alternatives](research.md).

## Technical Context

Existing Python management app with Reflex, pytest and Playwright, hosted as today.
The [display data](data-model.md) lives only in the page's server state.

Flow: open the page → the filter options and the rows of the last 24 hours load →
the number follows → a filter or a picked search result starts again at the first 50
rows → **Show 50 more** adds the next 50 for the same period → on failure **Retry**
starts again at the first 50 rows with a new period. If only **Show 50 more** fails, the
same button tries again for the same period.

Layout: page header, then one wrapping row with the search field, the filters and the
number at its end, then one full-width card with the privacy line and the table. Below
768 px the filters stack and the table scrolls inside its card.

Reading order: heading, search and its results, channel, outcome, community, revision,
time, number, privacy line, table, **Show 50 more**.

Accessible use: native buttons and the existing select and table components. Search
results are buttons under the field. Their count and the number of conversations are
announced politely. Channel and outcome are words, never only a colour. A row that
hides agents has a focusable name list with the tooltip; other rows add no tab stop.
Focus stays on the control that was used, a failure is an alert, and **Retry** moves
focus to the card.

Checks: `ci.py quick`, `check` and `test` from `code/tools/scripts`; unit tests for the
service and state, and one keyboard journey in both themes with axe. The cases are the
risks named in [research](research.md#what-the-tests-prove). There is no test per field,
label or size. See [validation](quickstart.md).

## Reads

- Rows first, then the number, one after the other. A browser tab therefore uses at
  most one of the runtime's four parallel record reads. A busy runtime answers 503,
  which the page shows as a failed read.
- Both reads use the same `from`, `to` and filters, fixed when a filter is applied.
  **Show 50 more** reads only the list.
- An empty result costs one more list read with one row for the last 30 days, to tell
  the two empty texts apart.
- A row never starts a read. Each starting revision is read once. Only its agents' names
  and roles are kept on the server; the role tells Welcome and Goodbye apart, because both
  can be renamed.
- Each tab runs one load at a time. If a filter changes during a read, that load drops
  the answer and reads again with the latest choice, instead of a second load starting
  beside it. A late answer therefore never replaces a newer one.

## Access change

Impact: in the v2 shell, testers newly see agent and community names, published tool
names and revision numbers, plus the times, channels and outcomes of all conversations.
Prompts, settings, conversation content and callers stay closed to them. No role,
endpoint or contract changes. Editors can already read these names.

| Threat or failure | Control |
| --- | --- |
| Someone without the role reads conversations | The service checks the session and role before every read and returns 403 without data |
| The browser learns more than the table needs | The service returns only names, times and labels. Options are sent as positions, and the server refuses a position it didn't offer |
| Search text or ids reach the logs | The page's log event accepts only fixed values and counts, and request addresses aren't logged; a test proves both |
| Records or names can't be read | "Conversations unavailable" with **Retry**; the rows stay if only the number fails; a missing name reads "Unknown agent"; options that can't be read stay out until the next load |
| Many users read at once | One read per tab at a time, 50 rows per read and at most 1,000 rows |

Cost: no new resource. Opening the page adds two record reads (three if it is empty)
and two configuration reads, plus one for each starting revision not read before.

Rollout: the page ships with the v2 shell, which is off by default and in every
checked-in environment. Nothing here turns it on.

Success and failure checks: an editor and a tester get rows, a session without a role
gets nothing, the legacy composition has no conversations service, and a failed read
shows no old number.

Recovery: leave v2 unselected or revert the change. Nothing is stored, so nothing has
to be restored.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Constitution Check

Passes before and after design with **one exception**: the independent security review
of the testers' access is deferred under the disabled increment exception (X). It is
due before v2 is first switched on or any affected live operation, whichever comes
first; owner @marvinbuss, activation issue #297, details in the [ledger](gates.md).
The approval must confirm it. Pull request reviews aren't deferred.

The server checks every read and returns the least it can (II). Docs change with the
code (III). Tests come first (IX), approval precedes code (XI), shared harness files
stay untouched (XIII), and the page meets WCAG 2.2 AA in both themes (XVII).

## Project Structure

All paths except `docs/` are under `code/management/`.

- `management_app/state/conversations.py` (new): the service with role check, reads and
  names, and the page state.
- `management_app/pages/conversations.py` (new): the page.
- `management_app/state/overview.py`: make the existing role check reusable instead of
  copying it.
- `management_app/observability.py`: one log event with fixed fields.
- `management_app/composition.py`, `management_app/page_registry.py` and
  `tests/editor_app.py`: a few lines each to connect the service and the navigation entry.
- `docs/management-frontend.md`, `docs/testing.md` and `docs/security.md`.

#130, #131 and #147 also touch `page_registry.py`. Merge `main` before the first code
change and before the last push. If the Live now card isn't on `main` by then, **Open
conversations** stays out.
