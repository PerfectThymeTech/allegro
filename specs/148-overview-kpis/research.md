# Decisions

- **Reader and calculation in the management app.** The runtime's aggregates return
  totals and intervals for any period. Rejected: a new runtime endpoint that returns
  ready figures, which changes a versioned contract for two cards; and a new endpoint
  for the browser, which the issue excludes.
- **Two reads per range**, one for the period and one for the one before, with the
  same "now" and at the same time. Rejected: one read over both periods, because
  "yesterday up to the same time" ends inside an interval and could not be separated.
- **Finished texts in the page state.** Rejected: sending the counts and calculating
  in the browser, which exposes more and splits the rules over two languages.
- **Shared read in memory.** Management runs as one replica, so one process serves all
  users. A kept result is looked up only after the role check. Rejected: a shared
  store, which adds infrastructure for a result that lives 60 seconds.
- **The 60 seconds run from the start of a read**, and the page refreshes when they are
  over. A new conversation then shows after about 60 seconds plus the read, and even
  behind both other ranges (three reads of at most 5 seconds) well within the two
  minutes of SC-002. Rejected: a fixed 60-second timer, which can arrive just before the
  result expires, or start with a result that is already 60 seconds old.
- **One range at a time.** The runtime refuses a fifth simultaneous record read
  (`caller_runtime/api/records.py`). Three ranges with two reads each would need six,
  and #147, #149 and #161 share the limit. Rejected: a higher limit, which changes the
  runtime.
- **Just after midnight UTC** a kept result can still be the day before, for about a
  minute. This follows from the issue ("Keep each result for 60 seconds") and the
  limit of one read per 60 seconds in
  [the planning guidance](https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8088888495).
- **A text for the line.** Its first, last, lowest and highest interval say in words
  which way it went and how far ([Q8](https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8089426582)).
  Rejected: only the lowest and highest, which are the same for a rising and a falling
  line; every interval, up to 24 numbers per card; and hiding the line from screen
  readers, because the change compares two periods and doesn't describe this one.
- **The range is a normal state value.** Reflex ties state to the tab and keeps it
  while the user moves between pages. After a server restart or a long absence the
  state is gone and 24 h is selected again. Rejected: the browser's own storage, a
  second place for the same value that needs checking; and the page address, which
  the issue excludes.
- **Late results are dropped by range.** After a read the state compares its range with
  the selected one. Going 1 h → 24 h → 1 h can show the first read's result, which is
  correct for 1 h. Rejected: cancelling the read, because others may wait for it.
- **Records must live at least 14 days**, because the 7-day comparison looks back that
  far. The defaults are 90 days, and 30 for test conversations. A shorter setting is
  possible and would understate the earlier figures without a sign, so the record
  runbook and the page's documentation name the 14 days. Rejected: reading the lifetime
  in the management app, which needs a new setting.
- **The first and last interval may be shorter.** For 1 h the period rarely starts on a
  five-minute mark, so the line has up to 13 points. Rejected: dropping the first one,
  which would hide conversations that the value counts.
- **Fixed duration bands in the log.** Every field of a frontend event comes from a
  closed set; bands keep that rule. Rejected: opening the writer to free numbers.
