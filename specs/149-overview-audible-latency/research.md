# Decisions

- **Calculate from the answers that #148 reads.** `totals.latency.audible` of #350 holds the
  number of turns and p50, p95 and p99 of the whole period, for the period and the one before.
  Rejected: a read of its own, which the issue excludes; and percentiles from buckets, which
  must never be averaged.
- **A range covers the conversations started in it.** The totals of #350 select conversations
  by their start and add all their turns, as the cards of #148 do. Rejected: turns by their
  own time, which needs other stored data and a read of its own.
- **Role check after the read of the rows, too.** Conversations checks the role only before its
  read, so a user who loses it meanwhile would still get those rows once. The Overview already
  checks twice.
- **Third entry of `Figures`.** `figures` is the one place that sees both answers. Rejected:
  returning the earlier answer from `read` too, which changes every caller; and a service of
  its own, which needs a second cache and role check.
- **Fields in `OverviewKpiState`, not a state of its own.** #161 needed one because its names
  arrive later. The latency arrives with the figures. Rejected: a new state, which would need its
  own lock order and range check.
- **`byChannel.voice` tells "no voice calls" from "no timed turn".** Without timed turns the
  runtime returns `audible: null` in both cases. Rejected: "No voice calls" for both, which would
  be false after calls with interrupted turns only.
- **Compare milliseconds, round for display.** The target is exceeded above 2,000 ms, and the
  change is the difference of the stored values, rounded once. Rejected: the difference of the
  rounded texts, which can be 0.1 s off.
- **A value just above 2.0 s would read "2.0 s · above target".** #350 stores fixed steps, where
  1.9 s is the last one below the target and 2.2 s the first above it, so this can't occur today.
  The rule stays correct if the steps change. Rejected: two decimals, which suggest more accuracy.
- **Accuracy in the docs only**
  ([Q1](https://github.com/PerfectThymeTech/allegro/pull/429#issuecomment-8112682614)).
- **`percentile_meters` extended.** Rejected: a second component for page state, because both
  would show the same thing. "above target" replaces "over target" for every use, so the console
  has one wording. The contract of #128 keeps its text as history; the component table in
  `docs/management-frontend.md` is the current one.
- **A cell in words.** The column shows "2.6 s above target" in the warning color. Rejected: a
  dot or a badge alone, which needs its own explanation.
- **No new log event.** The card adds no read that could fail. A missing `latency` means an older
  runtime, which its release already shows. Rejected: a failure in `overview.kpis`, which counts
  reads of the runtime.
