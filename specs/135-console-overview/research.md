# Decisions

- **Nothing live yet** is an active revision with no enabled community.
  `services/bootstrap.py` creates such a first revision, and the backend refuses
  calls until a community is enabled. Rejected: a new problem code for a missing
  revision, which changes the versioned contract.
- **A narrow reader for the live revision.** `require_reader` in `security.py`
  refuses testers' browsers `GET /v2/configuration`, and
  `test_live_tester_access.py` pins that. The test console already reads its
  settings in process after a role check, so the Overview follows that pattern and
  returns only the revision number and whether a community is enabled
  ([Q7](spec.md#clarifications)). Rejected: opening the configuration to testers,
  which exposes prompts; and a new endpoint, which adds a contract for one line.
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
