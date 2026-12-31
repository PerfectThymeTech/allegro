# Quickstart: check the way back

Run the commands from the repository root. In a new environment, run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once first.

## 1. The runtime

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_handover_rules.py \
  tests/integration/test_handover_return.py tests/integration/test_handover_boundaries.py \
  tests/integration/test_handover_paths.py
```

Expected: in Billing and in Tech, in text and voice, a request returns to the entry agent without an arrow. A
loop ends with an answer and without an error, at the step limit and at the time limit.

## 2. The Handovers tab

```bash
uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_handover_rows.py
uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_studio_inspector.py
```

Expected: the tab and the runtime list the same handovers. The locked row is there without an arrow, and
only the arrow's row with one.

## 3. Quick check

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

## 4. Test Lab, before the release

In `int`, with R16 or a revision with the same communities and arrows, once in text and once in voice:

1. Ask "Can you check order 4711 for me?". Order Status answers.
2. Say "Thanks. I also think I was charged twice on invoice 2002.".
3. Ask for something that neither agent can do, such as changing the bank account of the company.

Expected: in step 2 Billing Desk answers and nobody sends the caller to billing support. In step 3 an agent
says what it can't do, without an error. Record both results in the pull request or the release record.
