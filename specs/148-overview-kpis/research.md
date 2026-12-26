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
- **The 60 seconds run from the start of a read.** With a page that asks every 60
  seconds, a figure is at most about two minutes old, as SC-002 allows.
- **Just after midnight UTC** a kept result can still be the day before, for at most
  60 seconds. Accepted, because dropping it early would break the limit of one read
  per 60 seconds.
- **The range is a normal state value.** Reflex ties state to the tab and keeps it
  while the user moves between pages. After a server restart or a long absence the
  state is gone and 24 h is selected again. Rejected: the browser's own storage, a
  second place for the same value that needs checking; and the page address, which
  the issue excludes.
- **Late results are dropped by range.** After a read the state compares its range with
  the selected one. Going 1 h → 24 h → 1 h can show the first read's result, which is
  correct for 1 h. Rejected: cancelling the read, because others may wait for it.
- **Records live long enough.** They are kept at least 30 days, and the longest
  comparison looks back 14 days, so expiry can't distort it.
- **The first and last interval may be shorter.** For 1 h the period rarely starts on a
  five-minute mark, so the line has up to 13 points. Rejected: dropping the first one,
  which would hide conversations that the value counts.
- **Fixed duration bands in the log.** Every field of a frontend event comes from a
  closed set; bands keep that rule. Rejected: opening the writer to free numbers.
