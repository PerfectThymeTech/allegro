# Decisions

- **Nothing live yet** is an active revision with no enabled community.
  `services/bootstrap.py` creates such a first revision, and the backend refuses
  calls until a community is enabled. Rejected: a new problem code for a missing
  revision, which changes the versioned contract, and a new in-process reader.
- **One status state.** `StatusState` already fetches, refreshes and clears old
  data on failure. Rejected: a second state with its own request, which would
  duplicate that logic for #153.
- **Independent loads.** The revision loads in a background event so that a slow
  or failed read can't delay Service health. Rejected: one combined handler,
  which ties both failures together.
- **Idle is measured against the check time** from the same answer, not the
  management host's clock, so clock drift can't change a state.
- **Time today, otherwise date** is decided in the browser, because only the
  browser knows the user's time zone.
- **No Retry while loading.** The shared request ends after ten seconds, and a
  second one can't start before that ([Q4](spec.md#clarifications)).
