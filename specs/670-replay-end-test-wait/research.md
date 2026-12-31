# Decisions

| Topic | Decision | Why | Rejected |
| --- | --- | --- | --- |
| Signal for the handled end | The page closes the connection of the replay | It does so in the task that also enables the button, and the stand-in sees it | Waiting until "Compare with…" is enabled: it's hidden while the comparison is shown. The arrival of the message: the page may not have handled it yet |
| Order in the corrected tests | The confirmation is always held back first | Each run has the order that failed in CI, not only an unlucky one | Only waiting for the close: it passes too, but it doesn't show that the wait works |
| Close by the service | Not passed on | It could overtake the held message, and the page would report a lost connection | Holding both: more code for the same result |
| Place of `release` in the two tests of today | Right after "Replay finished." (Q4) | The page gives up after 10 seconds, so the confirmation is held only for a moment | Just before "Back to session": all checks of the comparison would have to fit into the 10 seconds |
| Proof of the upper limit | The helper drops the message once (Q3) | `release` then fails while it waits for the message | Not sending it on: the page closes the connection itself after 10 seconds, and `release` would pass |
| Shared code | One small helper in the test file | Three tests need the same steps | A copy in each test |
| Variants of the new test | One | Focus and reason don't depend on width or theme | The three variants of the keyboard test |
| Number of rounds | Voice test 3, others 20, or 10 if the time gets short (Q1, Q2) | The held confirmation is the real proof | 20 rounds for the voice test: it is by far the slowest of the three |

## What is known and what isn't

- With the confirmation held back, the three variants of the keyboard test and the voice test
  of today fail on the focus check.
- A scratch copy with the whole design passed once with two endless loops per CPU, twice the
  load that SC-002 asks for: the keyboard test in its three variants, the new test and the voice
  test. There, `release` came just before "Back to session". It took 4 minutes, of which the preparation took 96 seconds and the voice test 107.
- Without a hold in the voice test, the same five passed once with one loop per CPU in 132
  seconds: about 43 seconds of preparation, 6 for each variant of the keyboard test, 2 for the
  new test and 62 for the voice test. So 20 rounds of the keyboard test and the new test take
  about 25 minutes, 10 rounds about half of that, and three rounds of the voice test about 6
  minutes. That fits into one session of 59 minutes, but leaves little room for a repair.
- The new test has not been seen failing yet. T003 does that.
