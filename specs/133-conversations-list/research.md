# Decisions

- **Read in the page's server state.** The Overview does the same after a role check.
  Rejected: an endpoint for the browser, which adds a contract and shows ids.
- **Number from the aggregates.** The list has no total. Both reads get the same period
  and filters. The number is marked as incomplete when either answer says so. Rejected:
  counting the loaded rows, which is wrong beyond the first page.
- **Rows before the number.** Rejected: both at once, which uses two of the runtime's
  four parallel reads for one tab.
- **A fixed period.** The list cursor is bound to the exact period and filters, so
  conversations that start later can't shift or repeat rows. Rejected: a period that
  moves with each page, which the cursor refuses.
- **Names per starting revision.** Revisions never change, so names stay in a bounded
  cache in memory. A failed lookup isn't kept, so the next read tries again. Rejected:
  the published revision's names, which are wrong for older conversations.
- **Buttons as search results.** Results are native buttons under the field. Rejected:
  an editable combobox, which needs its own JavaScript for the same choice.
- **One search choice at a time.** A picked agent, tool or id replaces the last one,
  because the issue has one search field.
- **Positions instead of ids for options.** The server keeps the offered ids and accepts
  only what it offered. Rejected: ids in the page, which the table doesn't need.
- **Own check for "No conversations yet".** One row for 30 days answers it, and only
  when a result is empty. Rejected: guessing from the filters, which would claim that
  there are no conversations when only the last 24 hours are empty.
- **No setting for limits.** 50 rows, 1,000 rows and the four periods come from the
  issue.

## What the tests prove

Combined filters; rows and number for the same period; 1,000 rows without repeats or
gaps; a late answer after a filter change; a failed read of the rows and of the number;
an older revision; an unknown agent; running and incomplete results; an id beside other
filters; a user without a role; and that no search text, id or content reaches the logs
or the browser.
