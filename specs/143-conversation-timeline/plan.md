# Implementation Plan: Console v2 Conversations - detail timeline

**Branch**: `copilot/add-conversation-detail-timeline` | **Date**: 2026-12-27 | **Spec**: [#143](spec.md)

## Summary

Selecting a row of the Conversations table reads that one record on the server, turns it
into a short list of entries and shows them in a panel beside the table. Three small
fixes from the review of #366 come along: names are read once, a search suggestion can't
turn into its neighbor, and the keyboard reaches the table's scroll area.

Rationale: `RecordClient.detail()` already returns the whole record with at most 256
events, so there is no endpoint, paging, storage, setting, Terraform or dependency to
add. Turning the record into entries on the server keeps ids and unused fields away from
the browser; [rejected alternatives](research.md).

## Technical Context

Existing Python management app with Reflex, pytest and Playwright, hosted as today. The
[display data](data-model.md) lives only in the page's server state.

Flow: select a row → it is marked and the panel shows that it is loading → the panel
shows the conversation → selecting the row again reads it again → **Copy id** copies the
id and confirms it, or shows the id if the browser refuses. If the read fails, **Retry**
reads the selected conversation again.

Layout: above 1180 px the table is on the left and the panel, at most 340 px wide, on the
right, as on Releases and Judges. The panel stays in view while the page scrolls, and a
long timeline scrolls inside it. At 1180 px and below the panel follows the table with
its full height.

Reading order: table, **Show 50 more**, then the panel: heading, start and length with
the channel, the four values, the timeline from top to bottom, **Copy id**.

Accessible use: the shared table becomes a grid with its existing arrow keys, Enter and
Space, so it is one tab stop, plus one for its named scroll area. The grid already says
"Row 3 selected"; that is the one announcement. The panel therefore has no live text for
loading or for its content, only an alert for a failed read or a record that is gone, and
a status for the copy. After **Retry** the focus moves to the panel, because the button
disappears. The timeline is an ordered list. Refused, failed and denied events say so in their text, and
the color only repeats it. The timeline's scroll area has a name and can be focused.

Checks: `ci.py quick`, `check` and `test` from `code/tools/scripts` with Ruff, mypy and
pytest; unit tests for the entries, the read and the selection, and one keyboard journey
in both themes with axe. The cases are the risks named in
[research](research.md#what-the-tests-prove). See [validation](quickstart.md).

## Reads

- `detail` in the existing Conversations service checks the session and role, reads one
  record and looks up names in its starting revision. A record that is gone is its own
  result, not a failure. The browser gets the id only after this check passed, also if the
  record is gone or can't be read.
- The panel uses the page's loading pattern: one record read at a time per tab. The newest
  selection waits, those in between are never read, and an answer that is no longer
  wanted is dropped. The panel is emptied when a new read is asked for, so it never shows
  one conversation under another selection.
- With the page's own reads a tab uses at most two of the runtime's four parallel record
  reads. A busy runtime answers 503, which the panel shows as a failed read.
- The server keeps the ids of the shown rows under keys that a tab never uses twice, and
  accepts only a key of the current list. A late click on a replaced row changes nothing.
- After a filter change the panel stays until the new rows are there. Then the row is
  marked again if it is listed, otherwise the selection is cleared.

## Fixes from the review of #366

- **Names**: the first reader of a revision starts the read and the others wait for the
  same one. A reader who leaves doesn't cancel it. A failed read isn't kept, as today.
- **Suggestions**: a suggestion's key stays with the same agent or tool for as long as
  the tab lives and is never given to another one. An agent or tool that was picked and
  that only an older revision has stays as the filter but isn't suggested.
- **Scroll area**: the shared table's scroll area gets a name and a tab stop, as in
  `components/charts.py`. Datasets uses the same table and gets it too.

## Access change

Impact: in the v2 shell, testers newly see the single events of a conversation with their
times, community, agent and tool names, and the id of the conversation they selected.
What was said, tool arguments and results, tool actions, error codes and who called or
tested stay closed to them. No role, endpoint or contract changes. Keyboard users get one
more tab stop at the tables of Conversations and Datasets.

| Threat or failure | Control |
| --- | --- |
| Someone without the role reads a conversation | The service checks the session and role before every read and returns 403 without data. The panel then has no id and no **Copy id** |
| The browser learns more than the panel shows | The service returns only finished texts; a test compares everything that is sent |
| Someone asks for a conversation that isn't in the table | The server accepts only a key from its own list of rows |
| An id reaches the logs | The log event accepts only outcome and duration; a test proves it |
| The record can't be read or is gone | "Timeline unavailable" with **Retry**, or "This conversation is no longer available." |
| Quick selections flood the runtime | One record read at a time per tab |

Cost: no new resource. Each selection adds one record read of at most 256 events, plus
one configuration read if the revision's names aren't known yet.

Rollout: the panel ships with the v2 shell, which is off by default and in every
checked-in environment. Nothing here turns it on.

Success and failure checks: an editor and a tester get the timeline, a session without a
role gets nothing, a failed read shows no earlier conversation, and the legacy
composition has no Conversations service.

Recovery: leave v2 unselected or revert the change. Nothing is stored, so nothing has to
be restored.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Constitution Check

Passes before and after design with **one exception**: the independent security review of
what testers newly see is deferred under the disabled increment exception (X). It is due
before v2 is first switched on or any affected live operation, whichever comes first;
owner @marvinbuss, activation issue #297, details in the [ledger](gates.md). The approval
must confirm it. Pull request reviews aren't deferred.

The server checks every read and returns the least it can (II). Docs change with the code
(III). Tests come first (IX), approval precedes code (XI), shared harness files stay
untouched (XIII), and the page meets WCAG 2.2 AA in both themes (XVII).

## Project Structure

All paths except `docs/` are under `code/management/`.

- `management_app/state/conversation_timeline.py` (new): turns a record and names into
  entries. It knows nothing about the page.
- `management_app/state/conversation_panel.py` (new): the selection, its read and the
  copy confirmation, as a part of the page's state.
- `management_app/components/conversation_panel.py` (new): draws the panel. State and
  drawing are separate files as for the other parts of the app.
- `management_app/state/conversations.py`: `detail`, the ids of the shown rows, marking
  the selection again after a load, and the two small fixes.
- `management_app/pages/conversations.py`: make the rows selectable, place the panel, and
  drop the tab stop inside the rows.
- `management_app/components/table.py`: the scroll area.
- `management_app/components/display.py`: a warning and an error color for timeline entries.
- `management_app/observability.py`: one log event with fixed fields.
- `docs/management-frontend.md`, `docs/security.md`, `docs/testing.md` and
  `docs/runbooks/monitoring.md`.

#149 adds a column to the same table at the same time, so the shared edits stay small.
Merge `main` before the first code change and before the last push.
