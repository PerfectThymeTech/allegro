# Quickstart: check that a conversation goes on

## Automated

From the repository root, after `ci.py prepare`:

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_model_health.py tests/integration/test_model_failure.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

Expected: everything passes. The first command covers every case below without Azure.

## In `int`, before the release

Needs an environment with two voice and two text models, and a person who may start tests. Open Test
Lab, pick a version, choose the case under "Pretend a failure" and start.

| Case | By | Expected |
| --- | --- | --- |
| The voice model refuses the start | voice | One greeting, then a normal conversation |
| The main text model fails | voice and text | Each question is answered |
| The main text model is too slow | voice and text | Each question is answered after about 6 seconds more; by voice at most one short remark before |
| The main models count as broken | voice and text | Each question is answered without a delay |
| Nothing works | voice | The call ends at its start; the page says that no model was available |
| Nothing works | text | The same, after the second message |

Afterwards:

- Start a test with "None": it behaves as always.
- The log has `test.model.replaced` for the first four cases, with codes that end with `_pretended`.
- **Overview** has no notice and no alarm was raised, because pretended failures don't count.

The [contract](contracts/model-failure.md) has the messages and codes. The
[plan](plan.md#size) says what is missing here if the pretended failures move to another issue.
