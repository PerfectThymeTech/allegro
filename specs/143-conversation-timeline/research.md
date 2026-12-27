# Decisions

- **Read in the page's server state.** The page already does this after a role check.
  Rejected: an endpoint for the browser, which adds a contract and shows more fields.
- **Read a record only when it is selected.** Rejected: keeping what the list returned,
  because #118 leaves the events to `detail()` and a running conversation changes.
- **Entries are made on the server.** The browser gets finished texts and a color name.
  Rejected: sending the record and formatting it there, which sends ids, tool actions and
  error codes that the panel doesn't show.
- **Compare events with their counts.** A record is also marked as incomplete when only
  its list of revisions is cut. "Later events weren't recorded" therefore appears only if
  a count is higher than the number of recorded events of that kind.
- **A fixed order for equal times.** Continued, handover, tool call, interruption, failed
  turn, then the recorded order. A tool call stands at the time it began. The end is
  always last and never earlier than the entry before it.
- **The page's loading pattern.** Rejected: cancelling the read of an earlier selection,
  which leaves the runtime working on it anyway.
- **One announcement.** The shared grid already announces the selected row. Rejected: a
  live region in the panel, which would say it twice.
- **Tooltip without its own tab stop.** Cells of a grid hold no controls, as the shared
  table requires. #133 made the agents' list focusable while the rows had no other use.
  The list stays in the tooltip and for screen readers.
- **Keys that belong to one suggestion.** Rejected: a version number per list, which
  would refuse a click that the user meant.
- **A color per entry, not only a dot.** The words carry the meaning. Rejected: an icon
  per kind of event, which the issue doesn't ask for.

## What the tests prove

Order of events, also at the same time; refused, failed, timed-out and denied events; a
running, a cut-off and a continued conversation; a record whose revisions alone are cut;
unknown names; a record that is gone; a failed read and **Retry**; a late answer and
skipped selections; a selection that a filter removes; a lost role; everything that is
sent to the browser, and that no id is in the logs. Plus one test for each fix: names are
read once for two readers, a click on an old suggestion list picks what was shown, and
the last column can be reached with the keyboard at 320 px.
