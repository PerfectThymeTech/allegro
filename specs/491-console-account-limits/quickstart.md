# Quickstart: Limits per account, and removing saved evaluation content

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). No Azure access.

## Tests

```bash
cd code/management
uv run --locked pytest -q tests/unit/test_security.py tests/unit/test_entra_login_settings.py
uv run --locked pytest -q tests/contract/test_drafts.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

| Expect | Proves |
| --- | --- |
| 10,000 unfinished sign-ins, then one more that is started and finished. The first one no longer works. An entry ends after 300 seconds, and a finished one works only once | FR-001, FR-002, SC-001 |
| The 21st sign-in of one account ends its first one. The sign-ins of another account stay, also when the total is reached | FR-010 |
| A closed page is forgotten after the time. An open one, and one whose state Reflex still has, are not, and another account can't use them | FR-003, FR-004, FR-005, SC-002 |
| An account at 100 connections or 500 pages is refused, and another one connects. The totals still refuse | FR-006, FR-007, SC-003 |
| Refused pages and dropped sign-ins leave no token, name or address in any log | FR-008 |

## Runbook

Read the new section in `docs/runbooks/evaluation.md` next to `adapters/evaluation_store.py`: each container,
field and ID is the one in the code. Then follow it on paper for a made-up dataset with three versions, once
completely and once stopped after the first delete. Both end with an empty result of the check (FR-009, SC-004).

## Undo

Revert the commits or deploy the previous image.
