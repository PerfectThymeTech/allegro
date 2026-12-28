# Quickstart: check the clock correction

Run each command from the repository root:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py e2e
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py quick
```

All of them pass. In `e2e`, `test_a_small_clock_step_keeps_the_test_session`
covers small steps on either application, before the connection and during the
session.

| Step of the system clock | Expected result |
| --- | --- |
| 900 ms back | The session opens, answers and ends normally; no log entry |
| 1500 ms back | Close code 1008, one `test.clock.refused` entry, and the test output names the close code and reason |
