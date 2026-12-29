# How to verify

Run from the repository root after the setup in `docs/development-setup.md`.

## Automated

```bash
cd code/management
uv run --locked pytest tests/browser/test_lab_recordings.py
uv run --locked pytest tests/browser/test_test_lab.py tests/browser/test_test_page.py tests/contract/test_recordings.py
cd ../infra/terraform/app_environment && terraform init -backend=false && terraform test
```

The new browser test answers for the recordings API with the same codes and fields as the
[contract tests](../../code/management/tests/contract/test_recordings.py). It expects:

| Case | Result |
|---|---|
| Session runs | "Recording is on" |
| Ended, 404, then an answer | the page says that it waits, then shows the player with the length and the day |
| 404 for one minute | "couldn't be found", no player |
| Incomplete; length 0 | the player and one sentence; one sentence without a player |
| Delete: cancel, 503, 204 | kept, kept with a sentence, gone also after a reload |
| Delete: 404 | not shown, "couldn't be found", still remembered |
| A request stays open for 10 seconds | **Try again** for a status; the recording stays for Delete |
| The tab opens again after a deletion in another tab | the row is gone; ready rows aren't asked for again |
| Expired entries, also of another tester | gone as soon as the page opens |
| Twelve remembered, then a reload | ten entries; no request before the tab opens |
| Second tester, same browser | nothing of the first tester |
| 404 or 503 for an earlier one | not shown; one line with **Try again**, also announced |
| Recording is off: nothing remembered, or a page instead of JSON | nothing of this shows |
| Recording is off, a remembered one still exists | it can be played and deleted |
| A second player or a new session starts | the first player stops |

The test also plays, pauses and jumps with the keyboard, and checks both themes at
320 px, the focus after the question and accessibility. Its clock is simulated, so no test waits a minute.

## By hand, after #267

1. Record a short session in `int`, end it, play it, jump to its middle, delete it and reload.
   This also shows that the runtime can create and extend a recording.
2. Before other people get access, check that the runtime can't overwrite, as the
   [runbook](../../docs/runbooks/recordings.md) says.
