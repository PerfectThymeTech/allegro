# Decisions

- **Calculate from the answer that #148 reads.** `byChannel` of each interval gives the chart;
  `byFirstCommunity` and the outcome `ended_at_routing` of the totals give the list. Rejected:
  a read of its own, which the issue excludes and which doubles the load on the runtime.
- **One load in `OverviewKpiState`.** It hands the result to the state of the new cards.
  Rejected: a second load event for the new cards. Two loads share a running read and a kept
  result, but a failure isn't kept, so each failed refresh would read twice, and the four cards
  could disagree. Also rejected: all fields in `OverviewKpiState`, because the issue asks for
  own modules.
- **Handing over on the server.** The state passes the answer to the other state in memory.
  Rejected: a Reflex event with the counts as arguments, because those travel through the browser.
- **The answer stays in memory for the same 60 seconds as the figures.** It holds counts and
  community identifiers, no content. Rejected: finished cards in the kept result, because names
  come from the published revision and can change within the minute.
- **Names looked up once per load.** Management reads the published revision as for Live now.
  A community is matched by its identifier, so a renamed one keeps its conversations and a removed
  one moves to "Other communities". Without any published revision the lookup counts as failed.
  Rejected: names from the record, because it stores only identifiers; and a cache of names, which
  adds a second lifetime to explain.
- **Largest remainder for the 100 %.** Each share is rounded down, then the missing points go to
  the largest remainders, and to the upper row when they are equal. The calculation uses whole
  numbers only. Rejected: normal rounding, which gives 99 or 101; and adjusting the last row, which
  can move it by several points.
- **Shared calculation for the chart.** Page state needs finished points, and #148 already does
  this for its line. Moving the calculation of `stacked_area` into a small module without interface
  code lets both use the same scale and peak. Rejected: a second scale in the service, which could
  drift; and sending the counts and drawing in the browser, which adds JavaScript for one card.
- **Channels must add up to the total** in every interval, otherwise both new cards are
  unavailable. Today each conversation has exactly one channel. Rejected: the same check in the
  shared reader, because it would also take down the cards of #148 once #121 allows two channels.
- **Handed back to routing** counts in both rows
  ([Q1](https://github.com/PerfectThymeTech/allegro/pull/417#issuecomment-8109597164)). Rejected: a
  second read that separates them.
- **Labels of days** are day and month, such as "21 Dec", with fixed English month names.
  Rejected: weekdays alone, because the first and the last of seven days are easy to confuse
  with the week before.
- **One event for the new cards.** Without it, a failed name lookup or a refused answer would show
  on the page and nowhere else. Rejected: another outcome in `overview.kpis`, which counts reads
  of the runtime.
