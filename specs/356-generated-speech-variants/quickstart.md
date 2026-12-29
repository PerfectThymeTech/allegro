# Quickstart: check generated speech and variants

## Automated

From the repository root, after `ci.py prepare` ([testing](../../docs/testing.md)):

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

| Proves | Tests |
| --- | --- |
| The operation: match, mismatch, permit, missing model, no text in the log | `code/backend/tests/contract/test_speech_endpoint.py` |
| All or nothing, cancel, restart, second start, role, missing model | `code/management/tests/integration/test_evaluation_speech.py` |
| Spread, no repeated variant, count, older versions stay readable | `code/management/tests/unit/test_evaluation_speech.py` |
| Dialog, progress, cancel, tester, keyboard and 320 pixels | `code/management/tests/browser/test_datasets.py` |

Every test uses a fake model. None calls Azure.

## By hand, once an environment has the speech model

1. As an editor, open a dataset with two text cases, choose **Generate speech** and two voices. The dialog says 2 new cases.
2. Start, reload the page and see the progress. At the end there is one new version with both cases. Play them.
3. Choose **Make synthetic variants** with two voices, two speeds and one noise, 3 per case. The number in the dialog is the number of new cases.
4. Start again and cancel. There is no new version, and the page says so.
5. As a tester, see that nothing can be started.

The limits and refusals are in [the contract](contracts/speech.md), the states in [data-model.md](data-model.md).
