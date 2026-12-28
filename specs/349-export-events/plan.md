# Implementation Plan: Console v2 Conversations - export events

**Branch**: `copilot/add-export-events-to-conversations` | **Date**: 2026-12-28 | **Spec**: [#349](spec.md)

## Summary

A new state module reads the matching conversations page by page through the client from
#118, builds the whole file in memory, writes the audit record and only then hands the file
to the browser. The page gets one button and a line for messages.

Rationale: the page's server state already holds the filters, the fixed period and the role
check, so the export adds no endpoint, stored file, setting, dependency or runtime change.
[Rejected alternatives](research.md).

## Technical Context

Existing Python management app with Reflex, pytest and Playwright, hosted as today. The
[file format](contracts/export-file.md) and the [audit record](data-model.md) are new.

Flow: **Export events** → the button is busy → the file is read, built and recorded → the
download starts and "Export ready: 128 conversations" appears. With too many matches or a
failure nothing downloads, and the message stays below the header. **Retry** starts a new
export with the page's current filters.

Layout: the button sits at the right of the page header and wraps below the heading on
narrow screens. The message line is between header and filters and takes no space while
empty.

Reading order: heading, **Export events**, message with **Retry**, then the filters.

Accessible use: native buttons from the existing components. "Export ready" is announced
politely; the limit and the failure are alerts. **Retry** moves the focus to **Export
events**, so it isn't lost when the message goes. No state is shown only by color.

Checks: `ci.py quick`, `check` and `test` from `code/tools/scripts`; unit tests for the
export and one browser journey. The cases are the risks named in
[research](research.md#what-the-tests-prove), not each field. See [validation](quickstart.md).

## How an export runs

1. Check the editor role, and again after waiting for another export. Take the query that the
   page's rows came from: its filters, their chosen names and its fixed period. If the page is
   about to load other filters, or an id is searched, do nothing.
2. Read pages of 100, one after the other, and check the role again after each. The runtime
   returns a continuation token only if another conversation matches. A token after 1,000
   conversations therefore means too many: stop, and show the message of the limits.
3. Look up the names in the revision that each conversation started with. Each revision is
   read once per export. Only ids that start with `revision-` are looked up: a test on a draft
   names a frozen copy, for which the repository raises an error. Such an id, and a revision or
   id that doesn't exist, reads "Unknown agent" or "Unknown community"; a failed read fails the
   export. The page's own lookup hides such failures, so the export doesn't use it.
4. Turn each page into lines at once. If all lines so far are larger than 10 MB, stop, and
   show the message of the limits. Put the first line in front at the end.
5. If the editor is still on the page, write the audit record. Then check once more that the
   role is there and the editor is still on the page, and send the file.

Leaving or reloading the page ends the export without a file. The whole run, including the
wait for another export on the same server, has 60 seconds. A filter change during the run
changes neither the file nor its record.

## Risks and controls

Impact: editors can take the events of up to 1,000 conversations out of the console at once.
They can already read the same events one conversation at a time. Roles, endpoints, the
runtime and the legacy console don't change.

| Threat or failure | Control |
| --- | --- |
| A tester or a signed-out person asks the server for an export | The role check comes before any read, after every page and before the file is sent; it refuses without data |
| The file holds content or a caller | Only what `RecordClient` returned goes into the file. It refuses any field outside the fixed record of #118, which has no such field. A test sends such a field through the real client |
| An export leaves no trace | The audit record is stored before the file is sent. If that fails, nothing downloads |
| A partial file | The file is sent in one piece after the last read, never in parts |
| Large exports use up memory or slow down others | At most 1,000 conversations and 10 MB; reading and recording take at most 60 seconds, one export at a time per server and one read at a time; the lines are built outside the event loop |
| Filters or ids reach the logs | The log event accepts only outcome, duration and count |
| The file outlives the console's rules | The documentation says that access rules and retention no longer cover it |

Cost: no new resource. An export makes at most ten record reads, one configuration read per
starting revision and one audit write.

Rollout: the button ships with the v2 shell, which is on in `int`. While conversation records
are off, the page lists nothing and the button stays disabled. A separate change switches
records on in `int`, probably before this merges; nothing here changes an environment file.
The review that had to come first is done, see below.

Success and failure checks: an editor gets a whole file and one audit record, also when a
match tested a draft. A tester, a failed page in the middle, a failed audit write, 1,001
matches, lines above 10 MB and records that are off give no file.

Recovery: revert the change. Audit records already written stay valid and expire as usual.
Downloaded files stay with the editors.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Constitution Check

Passes before and after design with **one exception**: the independent security and privacy
reviews of the design were deferred under the disabled increment exception (X). An independent
review agent has [done both](https://github.com/PerfectThymeTech/allegro/issues/287#issuecomment-8158947566)
on the code at `60c3b5f`. The review by another person stays due before other people or real
callers use an environment with records. Owner @marvinbuss, activation issue #287, details in
the [ledger](gates.md). Pull request reviews aren't deferred.

The server checks every read, and an export is recorded before it is handed over. Docs change
with the code (III). Every log event is in the monitoring runbook (VII). Tests come first,
approval precedes code (XI), shared harness files stay untouched (XIII), and the button and
its messages work with the keyboard and a screen reader in both themes.

## Project Structure

All paths except `docs/` are under `code/management/`.

- `management_app/state/conversation_export.py` (new): the export service and its page state.
- `management_app/pages/conversations.py`: the button and the message line.
- `management_app/services/audit.py`: the new audit action with its two fields.
- `management_app/composition.py` and `management_app/observability.py`: a few lines each to
  connect the service in v2 and to add its log event. The issue doesn't name these two files,
  but without them the export can't reach the audit store or write its log.
- `tests/editor_app.py`: connect the export for the browser test.
- `docs/management-frontend.md`, `docs/security.md`, `docs/testing.md` and
  `docs/runbooks/monitoring.md`.
