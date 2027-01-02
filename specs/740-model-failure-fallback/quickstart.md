# Quickstart: check that a conversation goes on

## Automated

From the repository root, after `ci.py prepare`:

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_model_health.py tests/integration/test_model_failure.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

Expected: everything passes. The first command covers every case below without Azure.

## In `int`, before the release

Needs an environment with two voice and two text models, and a person who may start tests. In Test Lab,
start one test by voice and one by text, ask three questions in each, and let one need a tool.

Expected: greeting, answers and the end are as before. The log has no `test.model.replaced`, unless a
model really failed, and no alarm was raised.

Nobody can cause a failure in `int` on purpose until PerfectThymeTech/allegro#763. That issue checks
each case there. The [contract](contracts/model-failure.md) has the messages and codes.
