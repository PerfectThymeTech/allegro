# Decisions

- **Extend `OverviewState`.** It already checks the role and reads the live revision. Rejected: a
  state of its own, which would read the same revision a second time and could disagree with the
  header.
- **Read the review of Releases.** `GET /draft/v1/review` returns the next revision, the changes, the
  problems, the overlaps and the communities that can't be reached in one answer. Rejected: running
  the checks here, which would be a second set of rules.
- **Read the list of drafts first.** It tells whether the person has a draft and how many colleagues
  do. A person without a draft then needs no review. Rejected: both at once, which calculates a
  review that nobody sees.
- **Hand over the status instead of reading it again.** `state/overview_traffic.py` gets its data the
  same way. Rejected: reading the status every 60 seconds, which would check the models again and
  change the Service health card.
- **Background events for `StatusState`.** Reflex 0.11.0 processes a normal event while it holds the
  lock of the page state (`reflex_base/event/processor/base_state_processor.py`, line 946), also
  while the event waits. Rejected: leaving it, because a status that takes 10 seconds would then
  break the two-second limit for the other checks.
- **Late answers count.** Rejected: dropping them, which would leave a known problem hidden for up
  to 60 seconds.
- **Failure of the draft doesn't fall back to live.** The live revision may be fine while the draft
  isn't, so the card would answer another question than the one asked.
- **A failed call is a call.** Service health shows its failure already.
- **A timer of its own, every 60 seconds.** It uses the existing `Interval`, which waits while the
  page is hidden. Rejected: the timer of the figures, whose period changes with its shared cache.
