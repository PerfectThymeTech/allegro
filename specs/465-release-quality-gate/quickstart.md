# Quickstart: Quality result before publishing

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). Models and
runtime are stand-ins, so no Azure access and no setting is needed.

## Tests

```bash
cd code/management
uv run --locked pytest -q tests/integration/test_quality_gate.py tests/integration/test_quality_runs.py
uv run --locked pytest -q tests/integration/test_release_approval.py tests/integration/test_judging.py tests/integration/test_audit_privacy.py
uv run --locked pytest -q tests/integration/test_evaluation_runs.py tests/integration/test_live_composition.py
uv run --locked pytest -q tests/contract/test_drafts.py tests/contract/test_notifications.py
uv run --locked pytest -q tests/unit/test_live_settings.py tests/unit/test_run_summary.py tests/unit/test_notifications.py
uv run --locked pytest -q tests/unit/test_attention.py tests/unit/test_overview_state.py tests/unit/test_datasets_state.py tests/unit/test_release_card_state.py
uv run --locked pytest -q tests/browser/test_release_card.py tests/browser/test_quality.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| One table with a row for each answer of the Quality page: with the gate only "passed" is published, without it every row is | FR-004, FR-007, FR-009, SC-002, SC-003 |
| A draft that changes after its run, also after the page has read "passed", is refused; changed back it is published | FR-003, FR-007 |
| Session, access token and the default prompts command without a draft are refused; the first configuration works | FR-010 |
| With approval and gate required, each unmet condition gives its own reason | FR-010 |
| Another editor with a draft of the same content is refused as "not run" and sees nothing of the run | FR-016, SC-005 |
| No start with the gate but without drafts or without evaluation | FR-011 |
| One event for each run that ends, only for its starter; none after a cancel or for the callers page | FR-012, FR-013 |
| Known text is in no log, audit record or event | FR-018, SC-006 |
| A result that takes longer than 5 seconds counts as not readable, and the rest of the review still comes | FR-009 |
| The tests of #466 pass unchanged after the move of the reader | FR-002, SC-004 |

## The keyboard journey

`tests/browser/test_release_card.py` does this with the keyboard alone, in both themes, against the app of
the test host with the gate required:

1. An editor opens **Releases** with a draft that failed. **Ready to publish?** says so with the number of
   conversations, and the button is off with the reason beside it.
2. They follow the link to **Quality**. The next result there is "passed".
3. They go back to **Releases**, read "Passed" and publish.

## Undo

Remove `CALLER_QUALITY_GATE`: publishing works as before. Revert the commits to remove the rest.
