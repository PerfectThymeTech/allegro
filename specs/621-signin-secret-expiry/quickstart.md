# Quickstart: check the warning

Everything runs locally without Azure. In a new environment, run `<ci> prepare` once, where `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`.

```bash
uv run --directory code/tools --no-sync python -m pytest -q tests/test_check_environment.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| 10 days left fails, 30 days pass | FR-001, SC-001 |
| Exactly 14 days left and an ended secret fail, 15 days pass | FR-001 |
| No secret, no date, a malformed date and an unreadable registration fail, and so does a secret without a date next to one with 30 days | FR-002 |
| 10 and 30 days together pass, and so do 30 days with an ended one; 3 and 10 days together fail | FR-003 |
| A failure names the sign-in secret and, when known, the latest end, and no part of the secret | FR-004 |
| The other tests of the file pass | FR-005, SC-003 |

By hand: read the *Sign-in secret* entry of the runbook (FR-006). After the next deployment of `int`, look at
`secrets-present` in the job summary. That is the first time the check asks the real Entra for the date.
